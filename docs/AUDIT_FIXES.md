# Audit repair record — HelmetGuard 2.0

This revises the 16 findings in HelmetGuard_System_Audit.pdf. The historical audit remains the baseline; this file records the changes and checks, not a claim of exhaustive defect freedom. Severity labels describe the original findings.

| ID | Original severity | Finding | Repair | Evidence / limit |
| --- | --- | --- | --- | --- |
| F01 | High | Truncated decode reported completion | Decoded-frame accounting detects material early end; Failed with <100% progress; readable evidence retained. | Actual shortened fast-start MP4 regression |
| F02 | High | Cleanup error wedged active worker | Guarded cleanup plus outer finally always releases worker lock/active ID. | Injected unlink, capture-release and writer-release failures |
| F03 | High | No automatic motorcycle/rider association | Added person/motorcycle model, strict head-to-person-to-bike checks and Unknown reasons. | Geometry tests + two-real-model integration; accuracy remains unmeasured |
| F04 | Medium | Late stop changed a terminal state | State lock plus conditional stop update; terminal stop is idempotent. | Late/repeated stop regression |
| F05 | Medium | Second instance reset a live job | Side-effect-free Store constructor; OS ownership before migration/recovery. | Second-instance test leaves active job unchanged |
| F06 | Medium | Stale React polling overwrote new backend | Generation/serial guards, aborts, endpoint-bound state and mutation barriers. | Actual App test with delayed old-backend response |
| F07 | Medium | Timeout ended before response body | Timer remains active through body parsing; parent abort forwarded. | Slow-body and external-abort frontend tests |
| F08 | Medium | CSV/table search differed | Canonical filter encoder and shared server filter builder; per-field OR. | Cross-field nonmatch, Unicode, status/time and all-pages CSV tests |
| F09 | Medium | History stopped after six sources | Bounded source pages and explicit Show older videos. | App test reaches video 25; API bounded queries |
| F10 | Medium | Unbounded polling and N+1 reads | 20-source/50-observation pages, capped limits, aggregate queries, active/idle cadence. | One-connection history query and 121-observation page/export tests |
| F11 | Medium | Blocking decode in async upload route | Blocking API/disk/OpenCV routes use FastAPI thread-pool handlers; analysis stays in worker. | Slow-decode test permits concurrent event-loop work |
| F12 | Medium | No immutable run provenance | Cache loaded hashes/class map, code hash, settings, effective dedup window and library versions per run. | Model replacement/cache test; run-report and effective-window tests |
| F13 | Medium | Loose dependencies and blind setup stamp | Exact Python runtime lock; Node lock; stamp includes lock/platform; version/import preflight before reuse. | Locked Linux environment and runtime check; fresh Windows install pending |
| F14 | Low | Dense monolithic code | Separated storage, detection, engine, ownership, schemas and backup; React components/hook/API helper; formatted source/CSS. | Source review plus backend/frontend tests and production build |
| F15 | Low | Footnote/footer contrast too low | Raised audited muted text to #9ab4c3 while retaining dark reference styling. | Contrast calculation for audited colors and desktop visual inspection; not a full accessibility certification |
| F16 | Low | Unsafe live WAL backup instructions | Offline ownership-enforced SQLite backup API with referenced media and hash manifest; revised restore guide. | Refuses live owner; restore preserves image links and review |

All 16 findings have implementation changes. External acceptance limits remain in PROPOSAL_ALIGNMENT.md.
