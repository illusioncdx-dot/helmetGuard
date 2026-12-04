# Verification — HelmetGuard 2.0

Executed 25 November 2026 (Asia/Dhaka). This supersedes the v1 verification report; historical v1 audit artifacts remain the baseline.

## Automated results

- Backend: **46 passed** with two upstream deprecation warnings, `python -m pytest -q tests`.
- Frontend: **4 passed**, `npm test` (Node test runner, jsdom and the actual React App bundle).
- Production React build: successful, `npm run build`.
- Runtime versions/import preflight: recorded after the final check in test-results/runtime-check.txt.

Logs are in test-results/. Backend tests cover source input, media metadata/timestamps, explicit candidate rules, evidence retrieval, repeated observations, notes/restart, filters/export, missing evidence, exclusive jobs/stop, decode truncation, injected cleanup errors, second-instance ownership, legacy schema migration, pagination, event-loop responsiveness, model/run provenance and offline backup/restore. Controlled geometry tests include negative/ambiguous cases, carried helmets, neighboring people and separately detected passengers. They test rules with known boxes, not detector accuracy.

Frontend regressions cover full-body timeout, parent abort, filter encoding, source history beyond six records, and a delayed old-backend response after connecting to another endpoint. No full mobile-browser or accessibility certification was performed.

## Two real models, complete storage workflow

See real_model_smoke.json for the measured values and loaded model/code hashes. A three-second H.264 fixture repeated an already annotated project image: 30 decoded frames, six analyzed samples at 2 samples/second with a 0.30 save threshold. Both real models ran, one associated candidate was saved, and ten uncertain head detections were skipped across the samples. The fresh API integration run took approximately 6.039 seconds here (0.994 analyzed FPS including loading/encoding), and its candidate scored 0.4140.

The checks retrieved full-frame/crop images, served output byte ranges, matched filtered CSV, downloaded matching model provenance and retained the review after an app restart. The supplied helmet model's SHA-256 is unchanged. The fixture is not raw traffic and no independently labeled real-video accuracy claim follows from these values. The 0.30 test threshold was chosen to exercise storage, not recommended as an accuracy target.

## Browser walkthrough

The desktop React dashboard was exercised against the local Python API: native file-chooser selection, upload, two-model analysis, progress/result, saved rider association, head crop/full evidence viewer, dismissal with a note, source filtering, CSV download and run-report download. The review note remained available after a server restart and page reload. H.264 playback reported readyState=4, duration=3 seconds, 960x540, and no media error. The dark three-panel layout was visually inspected.

The internal preview process stopped during a subsequent check; it was restarted through the supported preview and the saved data remained intact. This was not treated as evidence of data loss or silently counted as uninterrupted uptime.

## Limits and reproduction

The Windows first-install launcher was reviewed but not executed on Windows; actual Lenovo laptop speed remains open under NFR-03. No original user traffic clip was supplied, and original-video precision/recall/Unknown/passenger coverage remain unmeasured. An intended operator usability session remains pending. The original dataset export's license/source/version record is incomplete.

Use the included models, lock files, README setup and development test commands to reproduce the software checks. Use scripts/benchmark.py and VIDEO_EVALUATION.md on the actual laptop/original clips for the remaining acceptance evidence. Passing regressions supports the repaired implementation; it does not prove there are no other defects.
