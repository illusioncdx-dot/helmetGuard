"""Acceptance regressions for the audit defects (now assert repaired behavior)."""

import asyncio
import csv
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import time
from unittest.mock import patch
import zipfile

import cv2
import httpx
import imageio_ffmpeg
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.backup import backup_data
from backend.schemas import AnalyzeSettings
from test_workflow import setup, clip, upload, finish, analyze


def test_truncated_video_never_claims_complete(setup, tmp_path):
    app, client, _ = setup
    raw = tmp_path / "raw.mp4"
    writer = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    rng = np.random.default_rng(4)
    for _ in range(30):
        writer.write(rng.integers(0, 256, (240, 320, 3), dtype=np.uint8))
    writer.release()
    fast = tmp_path / "fast.mp4"
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(raw),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(fast),
        ],
        check=True,
    )
    data = fast.read_bytes()[: int(fast.stat().st_size * 0.58)]
    ident = upload(client, data).json()["id"]
    assert client.post(f"/api/videos/{ident}/analyze", json={}).status_code == 202
    result = finish(client, ident)
    assert result["status"] == "failed" and result["progress"] < 100
    assert (
        result["decoded_frames"] < result["total_frames"]
        and "Remaining footage" in result["error"]
    )
    assert client.get("/api/observations").json()["total"] >= 1


@pytest.mark.parametrize(
    "operation", ["raw-unlink", "capture-release", "writer-release"]
)
def test_cleanup_failures_always_release_worker(setup, clip, monkeypatch, operation):
    app, client, _ = setup
    ident = upload(client, clip).json()["id"]
    engine = app.state.engine
    original_unlink = Path.unlink
    original_capture = cv2.VideoCapture
    original_writer = cv2.VideoWriter
    if operation == "raw-unlink":

        def unlink(path, *args, **kwargs):
            if str(path).endswith(".raw.mp4"):
                raise PermissionError("Injected file lock")
            return original_unlink(path, *args, **kwargs)

        monkeypatch.setattr(Path, "unlink", unlink)
    else:

        class Wrapper:
            def __init__(self, *args, **kwargs):
                self.inner = (
                    original_capture
                    if operation == "capture-release"
                    else original_writer
                )(*args, **kwargs)

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def release(self):
                self.inner.release()
                raise PermissionError("Injected release failure")

        monkeypatch.setattr(
            cv2,
            "VideoCapture" if operation == "capture-release" else "VideoWriter",
            Wrapper,
        )
    engine.lock.acquire()
    engine.active_id = ident
    app.state.store.update_video(ident, status="running")
    engine.process(ident, AnalyzeSettings())
    assert engine.active_id is None and not engine.lock.locked()
    assert app.state.store.video(ident)["status"] in {"completed", "failed"}


def test_late_and_repeated_stop_cannot_reactivate_terminal_job(setup, clip):
    app, client, _ = setup
    ident = analyze(client, clip)
    for _ in range(3):
        assert client.post(f"/api/videos/{ident}/stop").status_code == 200
        app.state.store.request_stop(ident)
    assert app.state.store.video(ident)["status"] == "completed"
    assert app.state.engine.active_id is None


def test_second_instance_does_not_touch_live_job(setup, clip):
    app, client, weights = setup
    ident = upload(client, clip).json()["id"]
    # A live owner is sufficient: no second constructor may recover its rows.
    app.state.store.update_video(ident, status="running")
    second = create_app(
        app.state.store.directory, weights, app.state.engine.detector.context_path
    )
    with pytest.raises(RuntimeError, match="Another HelmetGuard instance"):
        with TestClient(second):
            pass
    assert app.state.store.video(ident)["status"] == "running"
    app.state.store.update_video(ident, status="ready")


@pytest.mark.parametrize(
    "query", ["Campus", "traffic.mp4 Campus", "CAMPUS", "  Campus  ", "' OR 1=1--"]
)
def test_csv_and_table_share_exact_search_contract(setup, clip, query):
    _, client, _ = setup
    analyze(client, clip)
    page = client.get("/api/observations", params={"source": query}).json()
    rows = list(
        csv.DictReader(
            io.StringIO(client.get("/api/export.csv", params={"source": query}).text)
        )
    )
    assert {row["id"] for row in rows} == {row["id"] for row in page["items"]}


def test_lists_are_bounded_and_do_not_use_n_plus_one_connections(setup, clip):
    app, client, _ = setup
    for index in range(12):
        upload(client, clip, label=f"Source {index}")
    import backend.storage as module

    original = module.sqlite3.connect
    calls = []

    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    with patch.object(module.sqlite3, "connect", counted):
        page = client.get("/api/videos", params={"limit": 5, "offset": 0}).json()
    assert (
        len(calls) == 1
        and len(page["items"]) == 5
        and page["total"] == 12
        and page["next_offset"] == 5
    )
    other = client.get("/api/videos", params={"limit": 5, "offset": 5}).json()
    assert not ({v["id"] for v in page["items"]} & {v["id"] for v in other["items"]})
    assert client.get("/api/videos", params={"limit": 101}).status_code == 422


def test_observation_paging_and_all_pages_export_agree(setup, clip):
    app, client, _ = setup
    analyze(client, clip)
    template = client.get("/api/observations").json()["items"][0]
    with app.state.store.connect() as db:
        for index in range(120):
            db.execute(
                "INSERT INTO observations (id,video_id,frame_index,video_time_seconds,label,confidence,bbox_json,image_relpath,crop_relpath,association_json,created_at) "
                "SELECT ?,video_id,?,?,label,confidence,bbox_json,image_relpath,crop_relpath,association_json,created_at FROM observations WHERE id=?",
                (f"page-{index}", index, index / 10, template["id"]),
            )
    ids = set()
    for offset in [0, 50, 100]:
        page = client.get(
            "/api/observations", params={"limit": 50, "offset": offset}
        ).json()
        assert len(page["items"]) <= 50 and page["total"] == 121
        ids.update(row["id"] for row in page["items"])
    rows = list(csv.DictReader(io.StringIO(client.get("/api/export.csv").text)))
    assert len(ids) == 121 and ids == {row["id"] for row in rows}


def test_run_report_records_effective_slow_sampling_window(setup, clip):
    app, client, _ = setup
    ident = upload(client, clip).json()["id"]
    response = client.post(
        f"/api/videos/{ident}/analyze",
        json={"save_threshold": 0.7, "sample_fps": 0.5},
    )
    assert response.status_code == 202
    assert finish(client, ident)["status"] == "completed"
    report = client.get(f"/api/videos/{ident}/report")
    assert report.status_code == 200
    assert report.json()["manifest"]["deduplication"]["last_seen_seconds"] == 4
    assert report.json()["manifest"]["sample_fps"] == 0.5


def test_loaded_model_manifest_survives_later_file_replacement(tmp_path, monkeypatch):
    import hashlib
    import ultralytics
    from types import SimpleNamespace
    from backend.detection import Detector

    heads, context = tmp_path / "best.pt", tmp_path / "context.pt"
    heads.write_bytes(b"first-checkpoint")
    context.write_bytes(b"context-checkpoint")

    def fake_model(path, **kwargs):
        return SimpleNamespace(
            names=(
                {0: "With Helmet", 1: "Without Helmet", 2: "licence"}
                if str(path) == str(heads)
                else {0: "person", 3: "motorcycle"}
            )
        )

    monkeypatch.setattr(ultralytics, "YOLO", fake_model)
    first = Detector(heads, context)
    first.load()
    initial = first.loaded_manifest["head_weights_sha256"]
    heads.write_bytes(b"replacement-checkpoint")
    first.load()
    assert first.loaded_manifest["head_weights_sha256"] == initial
    second = Detector(heads, context)
    second.load()
    assert second.loaded_manifest["head_weights_sha256"] != initial
    assert (
        second.loaded_manifest["head_weights_sha256"]
        == hashlib.sha256(heads.read_bytes()).hexdigest()
    )
    assert (
        first.loaded_manifest["association_rule"]
        and first.loaded_manifest["code_sha256"]
    )


def test_upload_decoder_does_not_block_event_loop(setup, clip, monkeypatch):
    app, _, _ = setup
    original = cv2.VideoCapture

    class SlowCapture:
        def __init__(self, *args, **kwargs):
            self.inner = original(*args, **kwargs)

        def read(self):
            time.sleep(0.25)
            return self.inner.read()

        def get(self, key):
            return self.inner.get(key)

        def release(self):
            return self.inner.release()

    monkeypatch.setattr(cv2, "VideoCapture", SlowCapture)

    async def check():
        loop = asyncio.get_running_loop()
        tick = []
        start = time.monotonic()
        loop.call_later(0.01, lambda: tick.append(time.monotonic() - start))
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            response = await c.post(
                "/api/videos", files={"file": ("traffic.mp4", clip, "video/mp4")}
            )
        assert response.status_code == 201 and tick and tick[0] < 0.15

    asyncio.run(check())


def test_no_context_never_saves_candidate(setup, clip):
    app, client, _ = setup
    app.state.engine.predict = lambda frame, threshold: [
        {
            "label": "Without Helmet",
            "confidence": 0.99,
            "box": [20, 20, 60, 65],
            "association": {"status": "Unknown", "reason": "No motorcycle"},
        }
    ]
    ident = analyze(client, clip)
    assert client.get("/api/observations").json()["total"] == 0
    assert app.state.store.video(ident)["unknown_count"] > 0


def test_legacy_record_and_reviews_are_preserved_during_migration(tmp_path):
    # Use the exact shipped v1 DDL, not the new schema under test.
    from backend.storage import Store

    directory = tmp_path / "data"
    directory.mkdir()
    with sqlite3.connect(directory / "helmetguard.sqlite3") as db:
        db.executescript((Path(__file__).parent / "fixtures/v1_schema.sql").read_text())
        db.execute(
            "INSERT INTO videos (id,filename,source_label,file_relpath,status,created_at) VALUES ('old','old.mp4','Old source','videos/old.mp4','completed','2026-01-01')"
        )
        db.execute(
            "INSERT INTO observations (id,video_id,frame_index,video_time_seconds,label,confidence,bbox_json,image_relpath,crop_relpath,review_status,review_note,created_at) VALUES ('case','old',0,0,'Without Helmet',.9,'[1,1,10,10]','evidence/old.jpg','evidence/crop.jpg','Confirmed','Legacy note','2026-01-01')"
        )
    store = Store(directory)
    store.initialize()
    with store.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert "association_json" in {
            r[1] for r in db.execute("PRAGMA table_info(observations)")
        }
    saved = store.observation("case")
    assert (
        saved["review_status"] == "Confirmed"
        and saved["review_note"] == "Legacy note"
        and saved["association"] == {}
    )
    store.initialize()
    with store.connect() as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_backup_refuses_live_owner_then_restores_images_and_reviews(
    setup, clip, tmp_path
):
    app, client, weights = setup
    analyze(client, clip)
    record = client.get("/api/observations").json()["items"][0]
    client.patch(
        f"/api/observations/{record['id']}",
        json={"review_status": "Confirmed", "review_note": "Reviewed for backup test"},
    )
    with pytest.raises(RuntimeError, match="Another HelmetGuard instance"):
        backup_data(app.state.store.directory, tmp_path / "backup.zip")
    client.__exit__(None, None, None)
    result = backup_data(app.state.store.directory, tmp_path / "backup.zip")
    restored = tmp_path / "restored"
    with zipfile.ZipFile(result) as z:
        z.extractall(restored)
    second = create_app(
        restored / "data", weights, app.state.engine.detector.context_path
    )
    with TestClient(second) as c:
        saved = c.get("/api/observations").json()["items"][0]
        assert (
            saved["review_status"] == "Confirmed"
            and saved["review_note"] == "Reviewed for backup test"
        )
        assert (
            c.get(saved["image_url"]).status_code == 200
            and c.get(saved["crop_url"]).status_code == 200
        )
