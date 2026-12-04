# Proposal alignment — HelmetGuard 2.0

Compared with SE231_44-I2_G06_ProjectProposal(3).pdf (26 pages), especially requirements p.9, association/uncertainty rules p.11, and database plus evidence-folder design p.12. Review date: 25 November 2026, Asia/Dhaka.

Implementation and acceptance are separate. A passing software test verifies controlled behavior; it does not prove accuracy or speed on the user's original traffic clips and laptop.

| Proposal item | Revised implementation | Verification / status |
| --- | --- | --- |
| FR-01 Local recorded-video input — Must | Browser upload, validated readable metadata, local source saved | API and browser exercised |
| FR-02 Extract frames and preserve position — Must | OpenCV sampling; zero-based index; presentation timestamp or FPS fallback | Deterministic video checks and real-model smoke |
| FR-03 Boxes, labels and scores — Must | Suitable helmet/no-helmet overlays; gray Unknown | Rule tests and visible browser result |
| FR-04 Suitable helmet status and uncertain cases — Must | Two detectors; head/person/motorcycle geometry; tiny, weak, conflicting, low-detail and ambiguous heads become Unknown | Geometry tests; actual model chain works. Raw-video coverage/accuracy pending |
| FR-05 Save possible no-helmet cases — Must | Explicit Without Helmet + threshold + association; full frame/crop, source, video time, score, box and association | Linked evidence retrieved; restart test |
| FR-06 Retrieve saved cases — Must | SQLite-backed table, selected case and evidence viewer | Browser walkthrough and API tests |
| FR-07 Reduce repeated observations — Should | One-to-one spatial/time grouping, IoU >= 0.35, effective window recorded | Repeat/multiple-head tests. Not identity tracking |
| FR-08 Live CCTV — Optional | Not added to recorded-video prototype | Deliberate optional boundary |
| FR-09 Notifications — Optional | Not added | Deliberate optional boundary |
| FR-10 Review decision and note — Must | Pending/Confirmed/Dismissed + note; original prediction retained | Browser note/dismissal; database restart; missing-evidence checks |
| FR-11 Search source/time/status — Must | Server pagination and one shared CSV/table query | Cross-field, Unicode, time/status and 121-row tests |
| FR-12 Validate source — Must | Extension/size/content/readability checks; specific errors | Empty/corrupt/unsupported/oversize paths exercised |
| FR-13 Accounts — Optional | Not added | Local supervised use |
| FR-14 Login — Optional | Not added | Local supervised use |
| NFR-01 Usable interface | React three-panel reference, readable status/notes, setup guide | Desktop developer walkthrough completed; operator acceptance/mobile browser still pending |
| NFR-02 Clear failures | Failed/truncated/interrupted/cancelled states, terminal-safe stop, surfaced errors | Decode, I/O cleanup, concurrency and bad-input regressions |
| NFR-03 Laptop performance measurement | Run reports + benchmark CLI capture machine/settings/runtime | Linux smoke measured; actual Windows Lenovo measurement pending |
| NFR-04 Data/image consistency | Relative paths + paired writes, explicit evidence checks, offline SQLite/media backup | Retrieval, restart, migration and restore checks |
| NFR-05 Dataset source and limited imagery | Source record and model hashes; no training images/user traffic bundled; no identity/OCR | Notebook/repository recorded. Exact original export license/terms pending |
| NFR-06 Understandable setup and code | Split frontend/backend modules, pinned runtime, tested launcher preflight, Windows steps | Build/tests pass on Linux; Windows installation not executed |

## Design choices and coverage

React supersedes the proposal's basic HTML UI at the user's explicit request. FastAPI supplies the Python web API in place of the proposal's Flask example; OpenCV, YOLO, SQLite and local evidence files retain their intended roles. No paid infrastructure is required for local operation.

The uploaded model cannot identify motorcycles because its classes are With Helmet, Without Helmet and licence. An included official YOLOv8n COCO model now supplies person/motorcycle context. Geometric matching is automatic and conservative. It supports separate detected people on one motorcycle, but crowding, occlusion and detector misses limit driver/passenger coverage; the prototype must report this limitation rather than invent a helmet decision.

One run is active per data directory. Existing v1 cases and reviews are migrated intact, without inventing old model provenance or associations. New confirmation of an unassociated legacy case is blocked; re-uploading creates a new associated run.

## Acceptance items still open

1. Run original, independently labeled traffic clips and record positive/negative cases, false positives/negatives, Unknown coverage, passengers, pedestrians, carried helmets, neighboring riders, blur and occlusion.
2. Launch on Mamun's Windows laptop and measure the same original clip with the benchmark CLI; record the tested hardware and settings.
3. Preserve the exact original dataset export's README/license/data.yaml and match its source/version to the training input. The notebook URL alone does not establish that license.
4. Have an intended operator complete the upload/analysis/review/export walkthrough. A developer walkthrough is not a user study.

Optional CCTV, alerts and login are not outstanding mandatory work. Accuracy, speed, dataset terms and operator acceptance are not claimed complete by the software regression suite.
