"""A single admitted job, explicit terminal transitions and unconditional release."""

import json
import logging
import math
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import uuid

import cv2
from fastapi import HTTPException

from .detection import Detector, RecentCandidates, draw_detections
from .storage import ACTIVE, now

LOGGER = logging.getLogger("helmetguard")
PREVIEW_GRACE_SECONDS = 30


class Engine:
    def __init__(self, store, weights, context_weights):
        self.store = store
        self.weights = Path(weights)
        self.detector = Detector(weights, context_weights)
        self.lock = threading.Lock()
        self.state_lock = threading.RLock()
        self.cancel = threading.Event()
        self.shutting_down = threading.Event()
        self.thread = None
        self.active_id = None
        self.encoder = None

    def predict(self, frame, threshold):
        return self.detector.predict(frame, threshold)

    def start(self, ident, settings):
        with self.state_lock:
            if self.shutting_down.is_set():
                raise HTTPException(503, "The server is stopping.")
            if not self.detector.available:
                raise HTTPException(
                    503,
                    "Both best.pt and yolov8n.pt must be present in the models folder.",
                )
            if not self.lock.acquire(blocking=False):
                raise HTTPException(
                    409, "Another analysis is running. Stop it or wait for completion."
                )
            try:
                video = self.store.video(ident)
                if not video:
                    raise HTTPException(404, "Video not found.")
                if (
                    video["status"] not in {"ready", "failed", "interrupted"}
                    or video["observation_count"]
                ):
                    raise HTTPException(
                        409,
                        "This run has already been processed. Upload the source again to preserve its evidence and reviews.",
                    )
                self.cancel.clear()
                self.active_id = ident
                self.store.update_video(
                    ident,
                    status="running",
                    progress=0,
                    current_frame=0,
                    frames_inferred=0,
                    decoded_frames=0,
                    unknown_count=0,
                    error=None,
                    save_threshold=settings.save_threshold,
                    sample_fps=settings.sample_fps,
                )
                self.thread = threading.Thread(
                    target=self.process, args=(ident, settings), daemon=True
                )
                self.thread.start()
            except Exception:
                self.active_id = None
                self.lock.release()
                raise

    def stop(self, ident):
        with self.state_lock:
            video = self.store.video(ident)
            if not video:
                raise HTTPException(404, "Video not found.")
            if video["status"] in {"completed", "cancelled", "failed", "interrupted"}:
                return "This run has already ended. Saved evidence is retained."
            if self.active_id != ident:
                raise HTTPException(409, "This video is not currently being analyzed.")
            # Change state before the worker can observe cancellation; SQL is conditional.
            self.store.request_stop(ident)
            self.cancel.set()
            return "Stopping after the current frame. Saved evidence will be kept."

    def shutdown(self):
        self.shutting_down.set()
        self.cancel.set()
        if self.encoder is not None and self.encoder.poll() is None:
            self.encoder.terminate()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=15)
        return not (self.thread and self.thread.is_alive())

    @staticmethod
    def cleanup(action):
        try:
            action()
        except Exception:
            LOGGER.exception(
                "Best-effort media cleanup failed; worker ownership will still be released"
            )

    def write_preview(self, ident, image):
        """Publish only after closing a new JPEG; never overwrite an HTTP reader."""
        relative = f"previews/{ident}-{uuid.uuid4().hex}.jpg"
        path = self.store.directory / relative
        try:
            if not cv2.imwrite(str(path), image):
                raise RuntimeError("Could not save the preview. Check disk space.")
        except Exception:
            self.cleanup(lambda: path.unlink(missing_ok=True))
            raise
        return relative

    def prune_previews(self, ident, current_relative):
        """Keep recent URLs usable; Windows reader locks only defer housekeeping."""
        current = self.store.directory / current_relative
        entries = []
        try:
            for path in (self.store.directory / "previews").glob(f"{ident}-*.jpg"):
                try:
                    entries.append((path.stat().st_mtime, path))
                except OSError:
                    continue
        except OSError:
            LOGGER.debug("Preview directory is temporarily unavailable", exc_info=True)
            return
        entries.sort(key=lambda entry: entry[0], reverse=True)
        cutoff = time.time() - PREVIEW_GRACE_SECONDS
        for modified, path in entries[3:]:
            if path == current or modified >= cutoff:
                continue
            try:
                path.unlink(missing_ok=True)
            except OSError:
                LOGGER.debug("Keeping an in-use preview for later cleanup: %s", path)

    def encode(self, raw, temporary, final):
        import imageio_ffmpeg

        with tempfile.TemporaryFile() as errors:
            command = [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(raw),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(temporary),
            ]
            self.encoder = subprocess.Popen(
                command, stdout=subprocess.DEVNULL, stderr=errors
            )
            try:
                self.encoder.wait(timeout=120)
                if self.encoder.returncode:
                    raise RuntimeError(
                        "Could not finalize annotated video playback. Evidence images are retained."
                    )
                os.replace(temporary, final)
            finally:
                if self.encoder.poll() is None:
                    self.encoder.kill()
                    self.encoder.wait()
                self.encoder = None

    def process(self, ident, settings):
        started = time.perf_counter()
        cap = writer = None
        decoded = inferred = unknown = 0
        attempt = uuid.uuid4().hex
        raw = self.store.directory / "outputs" / f"{ident}-{attempt}.raw.mp4"
        temporary = self.store.directory / "outputs" / f"{ident}-{attempt}.encoding.mp4"
        terminal, reason = "failed", None
        try:
            video = self.store.video(ident)
            cap = cv2.VideoCapture(str(self.store.source_path(ident)))
            if not cap.isOpened():
                raise RuntimeError("OpenCV could not open the saved source.")
            self.detector.load()
            fps, total = video["fps"], video["total_frames"]
            stride = max(1, round(fps / settings.sample_fps))
            dedup_window = max(2.0, 2 * stride / fps)
            manifest = {
                **self.detector.loaded_manifest,
                "save_threshold": settings.save_threshold,
                "sample_fps": settings.sample_fps,
                "timestamp_method": "OpenCV presentation time when monotonic; nominal FPS fallback",
                "deduplication": {"iou": 0.35, "last_seen_seconds": dedup_window},
                "preview_storage": "immutable-jpeg-v1",
            }
            self.store.update_video(ident, manifest_json=json.dumps(manifest))
            scale = min(1, 1280 / max(video["width"], video["height"]))
            size = tuple(
                max(2, int(n * scale) // 2 * 2)
                for n in [video["width"], video["height"]]
            )
            writer = cv2.VideoWriter(
                str(raw), cv2.VideoWriter_fourcc(*"mp4v"), fps / stride, size
            )
            if not writer.isOpened():
                raise RuntimeError("Could not create the annotated output video.")
            recent = RecentCandidates(window=dedup_window)
            last_time = 0.0
            while not self.cancel.is_set():
                if not cap.grab():
                    tolerance = max(1, round(fps * 0.05))
                    if decoded < total - tolerance:
                        reason = f"Video decode stopped after {decoded} of {total} expected frames. Remaining footage was not analyzed."
                    break
                frame_index = decoded
                decoded += 1
                if frame_index % stride:
                    continue
                ok, frame = cap.retrieve()
                if not ok:
                    reason = f"Frame {frame_index} could not be decoded. Saved evidence is retained."
                    break
                pts = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
                seconds = (
                    pts
                    if math.isfinite(pts)
                    and pts >= last_time
                    and (pts > 0 or frame_index == 0)
                    else frame_index / fps
                )
                last_time = max(last_time, seconds)
                detections = self.predict(frame, settings.save_threshold)
                annotated = draw_detections(frame, detections, settings.save_threshold)
                writer.write(cv2.resize(annotated, size))
                unknown += sum(
                    d.get("association", {}).get("status") != "associated"
                    for d in detections
                )
                candidates = [
                    d
                    for d in detections
                    if d["label"] == "Without Helmet"
                    and d["confidence"] >= settings.save_threshold
                    and d.get("association", {}).get("status") == "associated"
                ]
                for index in recent.new_indices(
                    [d["box"] for d in candidates], seconds
                ):
                    self.save_observation(
                        ident, frame_index, seconds, frame, annotated, candidates[index]
                    )
                preview_rel = self.write_preview(ident, cv2.resize(annotated, size))
                inferred += 1
                elapsed = time.perf_counter() - started
                self.store.update_video(
                    ident,
                    current_frame=frame_index,
                    last_video_time=seconds,
                    decoded_frames=decoded,
                    frames_inferred=inferred,
                    unknown_count=unknown,
                    progress=min(99, decoded / total * 100),
                    preview_revision=inferred,
                    preview_relpath=preview_rel,
                    runtime_seconds=elapsed,
                    analysis_fps=inferred / max(elapsed, 0.001),
                    latest_associations=json.dumps(
                        [
                            {
                                "label": d["label"],
                                "confidence": d["confidence"],
                                **d["association"],
                            }
                            for d in detections
                        ]
                    ),
                )
                if inferred == 1 or inferred % 10 == 0:
                    self.prune_previews(ident, preview_rel)
            if not inferred and not self.cancel.is_set():
                raise RuntimeError(reason or "The video contained no readable frames.")
            # Close write handles before encoding, including on Windows.
            self.cleanup(cap.release)
            self.cleanup(writer.release)
            cap = writer = None
            if inferred and not self.shutting_down.is_set():
                with self.state_lock:
                    self.store.update_video(ident, status="finishing")
                final_rel = f"outputs/{ident}-{attempt}.mp4"
                self.encode(raw, temporary, self.store.directory / final_rel)
                self.store.update_video(ident, output_relpath=final_rel)
            terminal = (
                "cancelled"
                if self.cancel.is_set()
                else ("failed" if reason else "completed")
            )
        except Exception as error:
            LOGGER.exception("Analysis failed for %s", ident)
            reason = f"Analysis failed: {str(error)[:300]}"
            terminal = "cancelled" if self.shutting_down.is_set() else "failed"
        finally:
            # Cleanup errors cannot bypass terminal state, active ID or lock release.
            try:
                if cap is not None:
                    self.cleanup(cap.release)
                if writer is not None:
                    self.cleanup(writer.release)
                self.cleanup(lambda: raw.unlink(missing_ok=True))
                self.cleanup(lambda: temporary.unlink(missing_ok=True))
                elapsed = time.perf_counter() - started
                with self.state_lock:
                    total = (self.store.video(ident) or {}).get("total_frames", 1)
                    self.store.update_video(
                        ident,
                        status=terminal,
                        error=reason,
                        decoded_frames=decoded,
                        progress=(
                            100
                            if terminal == "completed"
                            else min(99, decoded / max(1, total) * 100)
                        ),
                        runtime_seconds=elapsed,
                        analysis_fps=inferred / max(elapsed, 0.001),
                    )
            finally:
                with self.state_lock:
                    self.active_id = None
                    self.lock.release()

    def save_observation(self, ident, index, seconds, frame, annotated, detection):
        if detection.get("association", {}).get("status") != "associated":
            return
        record_id = uuid.uuid4().hex
        image_rel, crop_rel = (
            f"evidence/{record_id}.jpg",
            f"evidence/{record_id}-crop.jpg",
        )
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = detection["box"]
        padding = max(24, (x2 - x1) * 0.65, (y2 - y1) * 0.65)
        left, top, right, bottom = (
            max(0, int(x1 - padding)),
            max(0, int(y1 - padding)),
            min(w, int(x2 + padding)),
            min(h, int(y2 + padding)),
        )
        if right <= left or bottom <= top:
            return
        full, crop = self.store.directory / image_rel, self.store.directory / crop_rel
        try:
            if not cv2.imwrite(str(full), annotated) or not cv2.imwrite(
                str(crop), frame[top:bottom, left:right]
            ):
                raise RuntimeError("Could not write evidence images. Check disk space.")
            with self.store.connect() as db:
                db.execute(
                    "INSERT INTO observations (id,video_id,frame_index,video_time_seconds,label,confidence,bbox_json,image_relpath,crop_relpath,association_json,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        record_id,
                        ident,
                        index,
                        seconds,
                        detection["label"],
                        detection["confidence"],
                        json.dumps(detection["box"]),
                        image_rel,
                        crop_rel,
                        json.dumps(detection["association"]),
                        now(),
                    ),
                )
        except Exception:
            self.cleanup(lambda: full.unlink(missing_ok=True))
            self.cleanup(lambda: crop.unlink(missing_ok=True))
            raise
