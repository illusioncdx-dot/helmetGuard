"""HTTP composition. Blocking I/O routes run in FastAPI's thread pool."""

import csv
import io
import json
import math
import os
from contextlib import asynccontextmanager
from pathlib import Path
import uuid

import cv2
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .detection import CODE_VERSION, RecentCandidates
from .engine import Engine
from .ownership import DataDirectoryLock
from .schemas import AnalyzeSettings, ReviewUpdate
from .storage import Store, now

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 500 * 1024 * 1024
VIDEO_EXTENSIONS = {".mp4", ".m4v", ".avi", ".mov", ".mkv", ".webm"}


def observation_filters(
    video_id: str | None = None,
    status: str | None = Query(None, pattern="^(Pending|Confirmed|Dismissed)$"),
    source: str = "",
    from_seconds: float | None = Query(None, ge=0),
    to_seconds: float | None = Query(None, ge=0),
):
    if (
        from_seconds is not None
        and to_seconds is not None
        and from_seconds > to_seconds
    ):
        raise HTTPException(422, "The start time must be earlier than the end time.")
    return dict(
        video_id=video_id,
        status=status,
        source=source.strip(),
        from_seconds=from_seconds,
        to_seconds=to_seconds,
    )


def create_app(data_dir=None, weights=None, context_weights=None):
    store = Store(data_dir or os.environ.get("HELMETGUARD_DATA_DIR", ROOT / "data"))
    engine = Engine(
        store,
        weights or os.environ.get("HELMETGUARD_MODEL", ROOT / "models/best.pt"),
        context_weights
        or os.environ.get("HELMETGUARD_CONTEXT_MODEL", ROOT / "models/yolov8n.pt"),
    )
    owner = DataDirectoryLock(store.directory)

    @asynccontextmanager
    async def lifespan(app):
        owner.acquire()
        try:
            store.initialize()
            yield
        finally:
            if await run_in_threadpool(engine.shutdown):
                owner.release()

    app = FastAPI(title="HelmetGuard API", version=CODE_VERSION, lifespan=lifespan)
    app.state.store, app.state.engine, app.state.owner = store, engine, owner
    origins = os.environ.get(
        "HELMETGUARD_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[x.strip() for x in origins.split(",") if x.strip()],
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type"],
    )

    def require_video(ident):
        item = store.video(ident)
        if not item:
            raise HTTPException(404, "Video not found.")
        return item

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "version": CODE_VERSION,
            "schema_version": 2,
            "model_available": engine.detector.available,
            "model_loaded": engine.detector.loaded_manifest is not None,
            "model_error": engine.detector.load_error,
            "model_name": "Helmet YOLOv8 + COCO rider context",
            "active_video_id": engine.active_id,
            "max_upload_mb": 500,
            "storage": "SQLite + local evidence images",
        }

    @app.get("/api/stats")
    def stats():
        return store.stats()

    @app.get("/api/videos")
    def videos(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        return store.list_videos(limit, offset)

    @app.post("/api/videos", status_code=201)
    def upload_video(file: UploadFile = File(...), source_label: str = Form("")):
        filename = (file.filename or "video").replace("\\", "/").split("/")[-1][:200]
        suffix = Path(filename).suffix.lower()
        if suffix not in VIDEO_EXTENSIONS:
            file.file.close()
            raise HTTPException(415, "Choose an MP4, MOV, AVI, MKV, M4V or WebM video.")
        ident, size = uuid.uuid4().hex, 0
        relative = f"videos/{ident}{suffix}"
        preview_rel = f"previews/{ident}.jpg"
        path = store.directory / relative
        cap = None
        try:
            with path.open("wb") as target:
                while chunk := file.file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise HTTPException(
                            413, "The video exceeds 500 MB. Choose a shorter clip."
                        )
                    target.write(chunk)
            if not size:
                raise HTTPException(422, "The selected file is empty.")
            cap = cv2.VideoCapture(str(path))
            ok, first = cap.read()
            fps = float(cap.get(cv2.CAP_PROP_FPS))
            total = float(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if (
                not ok
                or first is None
                or not math.isfinite(fps)
                or fps <= 0
                or not math.isfinite(total)
                or total < 1
            ):
                raise HTTPException(
                    422,
                    "OpenCV could not read this source. Export it as a standard MP4 and try again.",
                )
            if not cv2.imwrite(str(store.directory / preview_rel), first):
                raise HTTPException(
                    507, "Could not save the preview. Check available disk space."
                )
            height, width = first.shape[:2]
            with store.connect() as db:
                db.execute(
                    "INSERT INTO videos (id,filename,source_label,file_relpath,width,height,fps,total_frames,duration,size_bytes,preview_relpath,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        ident,
                        filename,
                        source_label.strip()[:200] or filename,
                        relative,
                        width,
                        height,
                        fps,
                        int(total),
                        int(total) / fps,
                        size,
                        preview_rel,
                        now(),
                    ),
                )
        except Exception as error:
            if cap is not None:
                Engine.cleanup(cap.release)
                cap = None
            Engine.cleanup(lambda: path.unlink(missing_ok=True))
            Engine.cleanup(
                lambda: (store.directory / preview_rel).unlink(missing_ok=True)
            )
            if isinstance(error, HTTPException):
                raise
            if isinstance(error, cv2.error):
                raise HTTPException(
                    422, "The source decoder could not read this video."
                ) from error
            if isinstance(error, OSError):
                raise HTTPException(
                    507,
                    "Source storage failed. Check free disk space and folder permissions.",
                ) from error
            raise
        finally:
            if cap is not None:
                Engine.cleanup(cap.release)
            file.file.close()
        return require_video(ident)

    @app.get("/api/videos/{ident}")
    def video(ident: str):
        return require_video(ident)

    @app.post("/api/videos/{ident}/analyze", status_code=202)
    def analyze(ident: str, settings: AnalyzeSettings):
        engine.start(ident, settings)
        return require_video(ident)

    @app.post("/api/videos/{ident}/stop")
    def stop(ident: str):
        return {"message": engine.stop(ident)}

    @app.get("/api/videos/{ident}/report")
    def run_report(ident: str):
        item = require_video(ident)
        return Response(
            json.dumps(item, indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="helmetguard-run-report.json"'
            },
        )

    @app.get("/api/observations")
    def observations(
        filters: dict = Depends(observation_filters),
        limit: int = Query(50, ge=1, le=100),
        offset: int = Query(0, ge=0),
    ):
        return store.observations(limit, offset, **filters)

    @app.get("/api/observations/{ident}")
    def observation(ident: str):
        item = store.observation(ident)
        if not item:
            raise HTTPException(404, "Observation not found.")
        return item

    @app.get("/api/observations/{ident}/evidence")
    def download_evidence(ident: str):
        item = observation(ident)
        path = (store.directory / item["image_url"].removeprefix("/media/")).resolve()
        if (
            not path.is_relative_to((store.directory / "evidence").resolve())
            or not path.is_file()
        ):
            raise HTTPException(404, "The evidence image is unavailable.")
        return FileResponse(
            path,
            media_type="image/jpeg",
            filename=f"helmetguard-case-{item['id'][:8]}.jpg",
        )

    @app.patch("/api/observations/{ident}")
    def review(ident: str, update: ReviewUpdate):
        item = observation(ident)
        if update.review_status == "Confirmed":
            evidence = store.directory / item["image_url"].removeprefix("/media/")
            if not evidence.is_file():
                raise HTTPException(
                    409,
                    "The evidence image is missing. Keep this case Pending until restored.",
                )
            if item["association"].get("status") != "associated":
                raise HTTPException(
                    409,
                    "This legacy case has no recorded motorcycle association. Re-analyze its source with both detectors before confirming.",
                )
        return store.review(ident, update.review_status, update.review_note)

    @app.get("/api/export.csv")
    def export(filters: dict = Depends(observation_filters)):
        columns = [
            "id",
            "filename",
            "source_label",
            "video_time_seconds",
            "frame_index",
            "label",
            "confidence",
            "review_status",
            "review_note",
            "image_url",
            "crop_url",
            "association",
        ]

        def generate():
            buffer = io.StringIO(newline="")
            writer = csv.writer(buffer)
            writer.writerow(columns)
            yield buffer.getvalue()
            for record in store.iter_observations(**filters):
                buffer.seek(0)
                buffer.truncate(0)
                values = []
                for name in columns:
                    value = record.get(name, "")
                    if isinstance(value, dict):
                        value = json.dumps(value)
                    if isinstance(value, str) and value.startswith(
                        ("=", "+", "-", "@", "\t", "\r")
                    ):
                        value = "'" + value
                    values.append(value)
                writer.writerow(values)
                yield buffer.getvalue()

        return StreamingResponse(
            generate(),
            media_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="helmetguard-observations.csv"'
            },
        )

    for folder in ["videos", "evidence", "previews", "outputs"]:
        app.mount(
            f"/media/{folder}",
            StaticFiles(directory=str(store.directory / folder), check_dir=False),
            name=f"media-{folder}",
        )
    assets = ROOT / "dist/assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/")
    def index():
        if not (ROOT / "dist/index.html").is_file():
            raise HTTPException(
                503, "Build the React interface with npm ci and npm run build."
            )
        return FileResponse(ROOT / "dist/index.html")

    return app


app = create_app()
