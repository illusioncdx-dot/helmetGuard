# HelmetGuard 2.0 — React video analysis and review

Local university prototype for **Helmet Detection for Motorcycle Riders**, DIU Group 06. The three-panel React dashboard follows the supplied dark teal reference: select a video, inspect detections, and review saved observations.

The proposal's local OpenCV + YOLO + SQLite workflow is implemented. The original helmet model has only head/plate classes, so a second included COCO detector supplies person/motorcycle context. Saving a candidate now requires both an explicit no-helmet prediction and an unambiguous geometric association. This is a conservative prototype, not a measured guarantee of rider recognition.

## Start on Windows

1. Install **64-bit Python 3.11 or 3.12** and select **Add Python to PATH**.
2. Extract the complete ZIP to a writable folder, such as `C:\Projects\HelmetGuard`.
3. Double-click **start-windows.bat**. The first launch downloads pinned Python dependencies; keep the terminal open and allow installation to finish.
4. Open **http://127.0.0.1:8000**. Later launches reuse and check the local environment.
5. Press Ctrl+C in the terminal to stop. Let shutdown finish before making a backup.

**Both `models/best.pt` and `models/yolov8n.pt`, plus the built React interface, are included. Node.js is not needed just to run the downloaded app.** A Kaggle account, dataset download, API subscription and paid hosting are unnecessary for local inference. First setup needs internet and sufficient disk space for PyTorch dependencies. Inference subsequently uses local files on CPU.

The launcher checks dependency versions and imports before trusting its setup stamp. `requirements.lock` pins the tested environment. Windows launch/install and performance on your laptop still need to be exercised on that machine; verification here used Linux/Python 3.12.

On Linux/macOS with Python 3.11/3.12, use `python3 launch.py`. For a manual setup:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS instead: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m backend.runtime_check
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

## Analyze a video

1. Select or drop a readable MP4, MOV, AVI, MKV, M4V or WebM, up to 500 MB. MP4/H.264 works well for the browser's original-video preview. Start with 10–30 seconds of original traffic footage.
2. Optionally set a source label, such as `Campus gate`.
3. Open **Analysis settings**. Defaults: 2 analyzed frames/second and 70% candidate-save confidence. Lowering the threshold may increase both candidates and mistakes. Model scores are not measured accuracy.
4. Click **Start analysis**. The backend uploads and validates the clip, then samples it in one background worker. Only one analysis runs at a time.
5. Inspect the annotated frame and **Rider checks**. Teal/red require a suitable association; gray means Unknown/uncertain. Tiny, low-detail, conflicting, low-confidence or ambiguous head/person/motorcycle regions are skipped. Missing helmet detections alone never mean no helmet.
6. A qualifying explicit `Without Helmet` prediction creates a **Pending** observation. Nearby repeated boxes are grouped. Select the row to inspect the full annotated frame and head crop.
7. Add a note and choose Pending, Confirmed or Dismissed. The review changes persist; the original label, score, position and association stay unchanged. A decision is an operator review, not an automatic enforcement action.
8. Search by filename/source, status and video-time range; optionally select **Current video only**. Results are paginated. **Export records** exports all matching rows, including matches on later pages. Source search uses the same per-field OR rule in the table and CSV.
9. **Video playback** / **Download annotated video** provide sampled H.264 output without audio. **Save run report** downloads model hashes, settings, association-rule version, library versions and processing statistics.
10. **Stop analysis** preserves existing evidence and finishes a partial output where possible. A material decode failure is marked Failed, below 100%; readable partial evidence remains available. Upload the source again for another run without overwriting old reviews.

Frame indices are zero-based. Timestamps use OpenCV presentation time when available and monotonic, with nominal `frame_index / fps` fallback. Variable-frame-rate timing can remain approximate. Output contains analyzed samples at their sampled playback rate, not every original frame. Observations count saved candidates, not unique riders.

## How React, OpenCV, AI and the database work together

React sends the selected video and settings to the Python HTTP API. OpenCV reads frames; the helmet model predicts head labels, and the context model detects people/motorcycles. Association and quality rules decide eligibility. The worker saves linked evidence files and SQLite metadata; React retrieves those records and persists review edits through the API.

```mermaid
flowchart TD
  R[React dashboard] --> A[FastAPI routes]
  A --> W[Single analysis worker]
  W --> D[OpenCV and two YOLO detectors]
  D --> Q[Quality and rider association]
  Q --> S[SQLite records and evidence files]
  A <--> S
  S --> R
```

| Code | Responsibility |
| --- | --- |
| `src/main.jsx` | Workspace composition and user actions |
| `src/components/` | Video source, results, observation review and dialogs |
| `src/hooks/useWorkspace.js` | Bounded polling, pagination, backend-switch cancellation and stale-response protection |
| `src/lib/api.js` | Full-response timeout, parent abort and canonical filter encoding |
| `backend/app.py` / `schemas.py` | API composition, input validation and thread-pool I/O routes |
| `backend/engine.py` | Single job, sampling, stop/failure transitions and unconditional worker release |
| `backend/detection.py` | Loaded-model provenance, quality checks, association, deduplication and drawing |
| `backend/storage.py` | SQLite schema/migration and shared bounded queries |
| `backend/ownership.py` | One OS-level owner per data directory |
| `backend/backup.py` | Offline SQLite snapshot and media backup |
| `launch.py` / `runtime_check.py` | Local environment installation and verification |

The proposal originally names Flask/basic HTML. React follows your later framework request; FastAPI retains the same local Python responsibilities. Live CCTV, accounts/login and notifications are optional proposal items and remain outside this recorded-video prototype. OCR, face identification and fines are outside its scope.

## Images and database storage

```text
data/
  helmetguard.sqlite3  Videos, original predictions, associations, reviews and run manifests
  videos/             Uploaded originals
  previews/           Latest annotated sample per video
  evidence/           Full annotated frames and cropped head images
  outputs/            Sampled H.264 output
```

SQLite stores relative image paths, while image bytes live in the linked evidence folder. Database records and image files must remain together. Only media folders are exposed by the API; the database itself is not served. The downloadable project contains no pre-populated cases or user traffic footage.

On first launch over an existing v1 data folder, the app adds schema-v2 fields and preserves reviews/evidence. Old runs cannot acquire trustworthy model provenance or rider associations retrospectively. Legacy cases remain viewable; newly confirming a case without a recorded association is blocked. Re-upload its source to create a new v2 run. Back up first before migrating important existing data.

### Consistent backup and restore

Stop the server and wait for its terminal to return, then use the project's environment:

```bash
python -m backend.backup --data-dir data --output HelmetGuard_Backup.zip
```

The command refuses while another app owns that directory. It uses SQLite's backup API (including committed WAL content), gathers every referenced media file and fails if any is missing. It creates a ZIP with `data/` plus a hash manifest. **Do not copy only the live SQLite file.**

To restore: stop the server; keep the existing data folder as a separate backup; extract the archive's `data` folder into the project; then restart. Do not merge different case folders or run two servers against the same directory. The helper backs up records/media, not model binaries or application source—keep the project ZIP too.

## Developer setup and checks

Node.js 20.19+ or 22.12+ is required only for React development. Set up the Python environment first, then:

```bash
npm ci
npm run dev
```

The dev command runs the API on 8000 and Vite on its printed URL. Vite proxies `/api` and `/media`. After editing React, run `npm run build`; the standard launcher serves the built assets and API together at localhost:8000. Python routes use synchronous handlers for blocking work, allowing FastAPI's thread pool to keep the event loop responsive. Use a single Uvicorn worker with the local data directory.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
npm test
npm run build
```

Tests use deterministic model doubles for controlled rule/failure cases. Real-model integration evidence and test logs are in `docs/VERIFICATION.md`, `docs/real_model_smoke.json` and `docs/test-results/`. Test-fixture rule coverage does not establish real-video accuracy.

For a performance measurement on your own laptop with an original video, after installing development requirements:

```bash
python scripts/benchmark.py --video "C:\Videos\traffic.mp4" --output HelmetGuard_Benchmark.json
```

The benchmark uses temporary case storage and records the machine, model hashes, sampling, elapsed time and analyzed FPS. Accuracy needs separately labeled original footage. See `docs/VIDEO_EVALUATION.md` for the acceptance record.

## API v2

Interactive documentation: http://127.0.0.1:8000/docs.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Schema version, files available, model-load error and active job |
| GET | `/api/stats` | Aggregate totals |
| GET | `/api/videos?limit=20&offset=0` | Bounded history, with total and next offset |
| POST | `/api/videos` | Multipart `file` plus optional `source_label` |
| GET | `/api/videos/{id}` | Selected source, progress, output and run manifest |
| POST | `/api/videos/{id}/analyze` | `{ "save_threshold": 0.7, "sample_fps": 2 }` |
| POST | `/api/videos/{id}/stop` | Request stop; terminal runs stay terminal |
| GET | `/api/videos/{id}/report` | Download run JSON |
| GET | `/api/observations?limit=50&offset=0` | Bounded filtered rows |
| GET | `/api/observations/{id}` | Full selected case |
| PATCH | `/api/observations/{id}` | `{ "review_status": "Dismissed", "review_note": "..." }` |
| GET | `/api/export.csv` | All rows matching the same filters |

Video/observation list responses are `{items,total,limit,offset,next_offset}`, not v1 bare arrays. Limits are capped at 100. Observation/export filters: `video_id`, `source`, `status`, `from_seconds`, `to_seconds`. Time is seconds within the clip. Notes allow up to 2,000 characters.

Environment overrides: `HELMETGUARD_DATA_DIR`, `HELMETGUARD_MODEL`, `HELMETGUARD_CONTEXT_MODEL`, `HELMETGUARD_ALLOWED_ORIGINS` (comma-separated exact origins for a separate frontend), and `HELMETGUARD_PYTHON` (Node dev launcher).

## Association and coverage limits

A head must have enough size/detail, pass the chosen confidence cutoff, overlap exactly one person's upper region, and that person must overlap one plausible motorcycle. The context detector uses COCO classes person=0 and motorcycle=3 with a 0.35 cutoff. Multiple plausible people/bikes or conflicting helmet labels are Unknown. Carried helmets below the head region cannot cover a rider under these rules. Distinct detected people on one bike can produce separate candidates, but crowded/occluded passengers may be skipped. These are geometric plausibility rules, not identity tracking or a validated passenger-coverage guarantee.

Nearby heads are grouped one-to-one at IoU ≥ 0.35 within a last-seen window of max(2 seconds, two sampled intervals). Motion and occlusion can cause duplicates or merge heads; no unique-rider count is promised. Missing context can reduce recall deliberately. Small, hidden or blurred heads and brief events between samples remain limitations. The fixed detail cutoff is heuristic and needs evaluation on representative footage.

`licence` is excluded from new dashboard detections and evidence generation; it is not OCR. Previously burned-in text in an uploaded image/video cannot be removed by the detector.

## Source record and proposal status

See **docs/PROPOSAL_ALIGNMENT.md** for FR/NFR mapping and **docs/AUDIT_FIXES.md** for the 16 audit repairs. **docs/DATASET_AND_MODEL_SOURCES.md** records your supplied notebook, actual weight hashes and the added context model. The training dataset is not bundled. Its exact original export license remains unverified from the supplied YAML/notebook; preserve the original dataset README/data.yaml before claiming that requirement complete.

The current implementation supports the proposal's required local video workflow. Three acceptance items still require external evidence: original-traffic accuracy/coverage, the Windows laptop run/performance measurement, and the exact dataset export/license record. Do not describe the project as fully validated until those are recorded.

## Online preview

The hosted URL previews the React interface. Static hosting cannot run PyTorch/OpenCV or store local SQLite evidence. Use the downloaded app at **http://127.0.0.1:8000** for actual detection and persistence. A separately hosted HTTPS Python API can be connected if configured to allow the frontend's exact origin. Browser restrictions may block HTTPS-to-HTTP-localhost connections; the same-origin local launcher avoids that setup.
