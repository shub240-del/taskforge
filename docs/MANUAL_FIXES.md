# Manual fixes log

**No generated task artifact (instruction.md, solution.patch, feature tests, F2P/P2P lists) was edited by hand.**
Every package in `tasks/click/` is emitted by `taskforge package` from pipeline state and recorded LLM answers.

Interventions on the *pipeline* during the build (each became a permanent code fix, not a per-task patch):

| When | Symptom | Fix in pipeline |
|---|---|---|
| Baseline | `test_deprecations.py` collection error in the fast local runner (needs package metadata) | Local executor installs the base distribution once and imports code under test via `PYTHONPATH` (also makes runs parallel-safe). |
| Packaging | Image build failed: `ZIP does not support timestamps before 1980` | Snapshot tar mtimes set to the base commit time (D3). |
| Harbor | `Static network policy inference…` abort | Removed verifier `network_mode` override (D5). |
| Ideation | Novelty guard rejected 9/14 ideas on existing identifiers | Guard checks only new identifiers against upstream (D11). |
| Generation | Model responses cut at `MAX_TOKENS` (thinking budget) | Output cap raised to 65,536; truncated answers never enter the cache. |
| Generation | Invalid JSON escapes from models (regex backslashes) | Tolerant JSON repair before failing; bad answers are dropped from cache and re-asked. |
| Generation | Free-tier quota (20 req/model/day) | Deterministic model pool and relay fallback (D15). |
| Repair loop | Feedback showed progress dots instead of the error | Failure capture keeps pytest's ERRORS/FAILURES section and short summary. |
