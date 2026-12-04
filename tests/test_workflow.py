"""Deterministic API integration tests; actual YOLO is tested separately."""

import csv
import io
import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app import RecentCandidates, create_app


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "traffic.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    assert writer.isOpened()
    for _ in range(30):
        writer.write(np.full((240, 320, 3), 80, dtype=np.uint8))
    writer.release()
    return path.read_bytes()


@pytest.fixture
def setup(tmp_path):
    weights = tmp_path / "test-weights.pt"
    weights.write_bytes(b"test-double-only")
    context = tmp_path / "context.pt"
    context.write_bytes(b"test-context-double")
    app = create_app(tmp_path / "data", weights, context)
    app.state.engine.detector.load = lambda: setattr(
        app.state.engine.detector, "loaded_manifest", {"test_detector": True}
    )
    app.state.engine.predict = lambda frame, threshold: [
        {
            "label": "Without Helmet",
            "confidence": 0.92,
            "box": [20, 20, 65, 70],
            "association": {"status": "associated", "rule_version": "test-fixture"},
        },
        {
            "label": "Without Helmet",
            "confidence": 0.45,
            "box": [100, 20, 145, 70],
            "association": {"status": "Unknown", "reason": "Low confidence"},
        },
        {
            "label": "With Helmet",
            "confidence": 0.97,
            "box": [200, 20, 245, 70],
            "association": {"status": "associated", "rule_version": "test-fixture"},
        },
    ]
    with TestClient(app) as client:
        yield app, client, weights


def upload(client, clip, filename="traffic.mp4", label="Campus gate"):
    return client.post(
        "/api/videos",
        files={"file": (filename, clip, "video/mp4")},
        data={"source_label": label},
    )


def finish(client, ident):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        video = client.get(f"/api/videos/{ident}").json()
        if video["status"] not in {"running", "stopping", "finishing"}:
            return video
        time.sleep(0.02)
    pytest.fail("Video job did not finish within 20 seconds")


def analyze(client, clip):
    response = upload(client, clip)
    assert response.status_code == 201, response.text
    ident = response.json()["id"]
    response = client.post(
        f"/api/videos/{ident}/analyze", json={"save_threshold": 0.7, "sample_fps": 2}
    )
    assert response.status_code == 202, response.text
    video = finish(client, ident)
    assert video["status"] == "completed", video
    return ident


def test_upload_video_metadata_and_invalid_input(setup, clip):
    _, client, _ = setup
    response = upload(client, clip)
    assert response.status_code == 201
    v = response.json()
    assert (v["width"], v["height"], v["total_frames"]) == (320, 240, 30)
    assert v["duration"] == 3
    assert client.get(v["preview_url"]).status_code == 200
    assert upload(client, b"broken", "broken.mp4").status_code == 422
    assert upload(client, b"", "empty.mp4").status_code == 422
    assert upload(client, b"text", "text.txt").status_code == 415


def test_larger_upload_and_filename_isolation(setup, clip):
    _, client, _ = setup
    # Valid MP4 with padding verifies multipart uploads larger than 1 MB.
    response = upload(client, clip + b"\0" * (3 * 1024 * 1024), "../../traffic.mp4")
    assert response.status_code == 201, response.text
    video = response.json()
    assert video["size_bytes"] > 3 * 1024 * 1024
    assert video["filename"] == "traffic.mp4"
    assert video["source_url"].startswith("/media/videos/")


def test_oversized_upload_is_rejected_and_partial_source_removed(
    setup, clip, monkeypatch
):
    app, client, _ = setup
    monkeypatch.setattr("backend.app.MAX_BYTES", len(clip) - 1)
    response = upload(client, clip)
    assert response.status_code == 413
    assert client.get("/api/videos").json()["total"] == 0
    assert list((app.state.store.directory / "videos").iterdir()) == []
    assert list((app.state.store.directory / "previews").iterdir()) == []


def test_end_to_end_evidence_dedup_and_browser_video(setup, clip):
    app, client, _ = setup
    ident = analyze(client, clip)
    video = client.get(f"/api/videos/{ident}").json()
    records = client.get("/api/observations").json()["items"]
    assert video["frames_inferred"] == 6
    assert video["progress"] == 100
    assert (
        len(records) == 1
    )  # Same head stays visible throughout; low confidence and helmets are excluded.
    candidate = records[0]
    assert candidate["frame_index"] == 0 and candidate["video_time_seconds"] == 0
    assert candidate["label"] == "Without Helmet" and candidate["confidence"] == 0.92
    assert candidate["review_status"] == "Pending"
    assert candidate["video_id"] == ident
    assert client.get(candidate["image_url"]).status_code == 200
    assert client.get(candidate["crop_url"]).status_code == 200
    output = client.get(video["output_url"])
    assert output.status_code == 200 and output.content[4:8] == b"ftyp"
    assert (
        client.get(video["output_url"], headers={"Range": "bytes=0-99"}).status_code
        == 206
    )


def test_review_note_and_evidence_survive_restart(setup, clip):
    app, client, weights = setup
    analyze(client, clip)
    record = client.get("/api/observations").json()["items"][0]
    result = client.patch(
        f"/api/observations/{record['id']}",
        json={
            "review_status": "Confirmed",
            "review_note": "Visible rider; helmet absent.",
        },
    )
    assert result.status_code == 200
    assert result.json()["confidence"] == record["confidence"]
    assert result.json()["bbox"] == record["bbox"]
    client.__exit__(None, None, None)
    restarted = create_app(
        app.state.store.directory, weights, app.state.engine.detector.context_path
    )
    with TestClient(restarted) as second:
        saved = second.get("/api/observations").json()["items"][0]
        assert saved["review_status"] == "Confirmed"
        assert saved["review_note"] == "Visible rider; helmet absent."
        assert second.get(saved["image_url"]).status_code == 200


def test_filters_and_csv_export(setup, clip):
    _, client, _ = setup
    ident = analyze(client, clip)
    assert (
        len(
            client.get(
                "/api/observations",
                params={
                    "source": "Campus",
                    "status": "Pending",
                    "video_id": ident,
                    "from_seconds": 0,
                    "to_seconds": 1,
                },
            ).json()["items"]
        )
        == 1
    )
    assert (
        client.get("/api/observations", params={"source": "other"}).json()["items"]
        == []
    )
    assert (
        client.get("/api/observations", params={"status": "Confirmed"}).json()["items"]
        == []
    )
    assert (
        client.get("/api/observations", params={"from_seconds": 1}).json()["items"]
        == []
    )
    assert (
        client.get(
            "/api/observations", params={"from_seconds": 5, "to_seconds": 1}
        ).status_code
        == 422
    )
    exported = list(csv.DictReader(io.StringIO(client.get("/api/export.csv").text)))
    assert len(exported) == 1 and exported[0]["filename"] == "traffic.mp4"
    assert exported[0]["review_status"] == "Pending"


def test_missing_evidence_cannot_be_confirmed(setup, clip):
    app, client, _ = setup
    analyze(client, clip)
    r = client.get("/api/observations").json()["items"][0]
    (app.state.store.directory / r["image_url"].removeprefix("/media/")).unlink()
    assert (
        client.patch(
            f"/api/observations/{r['id']}", json={"review_status": "Confirmed"}
        ).status_code
        == 409
    )
    assert (
        client.get("/api/observations").json()["items"][0]["review_status"] == "Pending"
    )


def test_stop_keeps_job_and_blocks_concurrent_run(setup, clip):
    app, client, _ = setup
    original = app.state.engine.predict

    def slow(frame, threshold):
        time.sleep(0.1)
        return original(frame, threshold)

    app.state.engine.predict = slow
    one, two = upload(client, clip).json()["id"], upload(client, clip).json()["id"]
    assert client.post(f"/api/videos/{one}/analyze", json={}).status_code == 202
    assert client.post(f"/api/videos/{two}/analyze", json={}).status_code == 409
    assert client.post(f"/api/videos/{one}/stop").status_code == 200
    assert finish(client, one)["status"] == "cancelled"
    assert client.get(f"/api/videos/{two}").json()["status"] == "ready"


def test_model_missing_and_invalid_review(setup, clip):
    app, client, weights = setup
    ident = upload(client, clip).json()["id"]
    weights.unlink()
    assert client.post(f"/api/videos/{ident}/analyze", json={}).status_code == 503
    assert (
        client.patch(
            "/api/observations/missing", json={"review_status": "Wrong"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/observations/missing", json={"review_status": "Pending"}
        ).status_code
        == 404
    )
    assert client.get("/api/videos/missing").status_code == 404
    assert client.get("/media/helmetguard.sqlite3").status_code == 404


def test_spatial_time_grouping_and_multiple_heads():
    recent = RecentCandidates()
    assert recent.new_indices([[10, 10, 30, 30], [100, 10, 120, 30]], 0) == [0, 1]
    assert recent.new_indices([[11, 10, 31, 30], [101, 10, 121, 30]], 1) == []
    assert (
        recent.new_indices([[12, 10, 32, 30]], 2.5) == []
    )  # Last seen at 1, not just initially at 0.
    assert recent.new_indices([[12, 10, 32, 30]], 5) == [0]


def test_processing_error_preserves_actionable_state(setup, clip):
    app, client, _ = setup

    def broken(*_):
        raise RuntimeError("Test decoder/model failure")

    app.state.engine.predict = broken
    ident = upload(client, clip).json()["id"]
    assert client.post(f"/api/videos/{ident}/analyze", json={}).status_code == 202
    result = finish(client, ident)
    assert (
        result["status"] == "failed" and "Test decoder/model failure" in result["error"]
    )
    assert client.get("/api/observations").json()["items"] == []
