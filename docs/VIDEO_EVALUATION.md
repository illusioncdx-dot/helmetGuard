# Original-video and laptop acceptance record

Use footage you are authorized to process. Keep original training/test separation and avoid publishing unnecessary evidence images. This record is intentionally unfilled because no original traffic video or direct laptop execution was available during this revision.

## Performance

Install development requirements, then run `python scripts/benchmark.py --video "path/to/original.mp4" --output HelmetGuard_Benchmark.json`. Use the same clip/settings when comparing runs. Record laptop model, CPU/RAM/OS, clip length/resolution/FPS, source hash, sample FPS, save threshold, two model hashes, sampled inference FPS, elapsed time, and completed/failed state. Cold model loading and output encoding are included in elapsed time; reported inference FPS is analyzed frames divided by whole-run elapsed time.

## Detection coverage

Choose separate original clips with: clear helmet/no helmet; pedestrian near a bike; two neighboring bikes; carried helmet; rider plus passenger; tiny/far heads; blur; occlusion; a crowded scene. Label suitable visible heads independently before inspecting the model result. Record video ID/time, head/rider reference, expected helmet status, model class/score, associated/Unknown result, saved case ID and operator decision.

| Clip / scene | Suitable labeled riders | Saved true cases | Saved false cases | Missed suitable no-helmet cases | Unknown heads | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| To be measured | | | | | | |

Use one declared matching rule/time window consistently. Report candidate precision = true saved candidates / all saved candidates. Report recall only with a complete independent set of eligible no-helmet references. Count Unknown/unsuitable coverage separately; do not silently remove hard scenes to inflate results. For duplicate analysis, define a reference event and count repeated saved cases separately. Grouped observations are not unique riders.

## Operator and startup acceptance

Record: Windows Python version; clean extraction and first install; startup URL; upload/start/stop; retrieve matching image/time; add note/change decision; refresh/restart; filter/export; offline backup/restore. Confirm that an intended operator can finish these steps without developer help. Record failures and actual time instead of assuming success from Linux tests.
