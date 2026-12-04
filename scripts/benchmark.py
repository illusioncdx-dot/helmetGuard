"""Measure NFR-03 on the actual laptop using a user-selected original video."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
from backend.app import create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument(
        "--output", default=Path("HelmetGuard_Benchmark.json"), type=Path
    )
    parser.add_argument("--threshold", type=float, default=0.7)
    parser.add_argument("--sample-fps", type=float, default=2)
    args = parser.parse_args()
    if not args.video.is_file():
        parser.error("The specified video does not exist.")
    with tempfile.TemporaryDirectory(prefix="helmetguard-benchmark-") as data:
        app = create_app(data)
        with TestClient(app) as client:
            with args.video.open("rb") as file:
                response = client.post(
                    "/api/videos", files={"file": (args.video.name, file, "video/mp4")}
                )
            if response.status_code != 201:
                parser.exit(1, response.text + "\n")
            ident = response.json()["id"]
            response = client.post(
                f"/api/videos/{ident}/analyze",
                json={"save_threshold": args.threshold, "sample_fps": args.sample_fps},
            )
            if response.status_code != 202:
                parser.exit(1, response.text + "\n")
            app.state.engine.thread.join(timeout=600)
            if app.state.engine.thread.is_alive():
                app.state.engine.stop(ident)
                parser.exit(
                    1, "The benchmark exceeded 10 minutes; use a shorter clip.\n"
                )
            result = client.get(f"/api/videos/{ident}").json()
            report = {
                "machine": {
                    "platform": platform.platform(),
                    "processor": platform.processor(),
                    "python": platform.python_version(),
                },
                "video_name": args.video.name,
                "video_sha256": hashlib.sha256(args.video.read_bytes()).hexdigest(),
                "source_duration_seconds": result["duration"],
                "status": result["status"],
                "error": result["error"],
                "elapsed_seconds": result["runtime_seconds"],
                "sampled_inference_fps": result["analysis_fps"],
                "frames_analyzed": result["frames_inferred"],
                "frames_decoded": result["decoded_frames"],
                "saved_candidates": result["observation_count"],
                "skipped_unknown_detections": result["unknown_count"],
                "manifest": result["manifest"],
                "note": "Performance measurement only; accuracy needs independent reference labels.",
            }
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, indent=2))
            print(args.output.resolve())


if __name__ == "__main__":
    main()
