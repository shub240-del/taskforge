# TaskForge: a self-verifying Harbor task factory

**Innodata AI Hackathon · Track 1 · Coding Task Factory**

TaskForge reads an approved repository at a pinned release commit and **automatically generates
feature-development task packages for Harbor v0.25**. Each package has a requirements document, a reference
patch, hidden acceptance tests, a hermetic environment, and metadata. Every task is then
**adversarially verified before it is certified**: tests must fail on the base commit and pass with the
reference; the whole existing suite must stay green; results must be stable; deliberately broken
implementations (AST mutants and an LLM Red Team) must lose reward; and the exact Harbor matrix must give
`nop = 0.0` and `oracle = 1.0`.

> Generate → adversarially verify → certify. One pipeline, Harbor-native output, every LLM call recorded and replayable.

## Results (pallets/click @ 8.5.1, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)

| Task | Behavioural axis | Diff. | F2P | Harbor nop | Harbor oracle | Mutation kill | Red team caught |
|---|---|---|---|---|---|---|---|
| [`click-mutually-exclusive-options`](tasks/click/click-mutually-exclusive-options) | option semantics | medium | 9 | **0.0** | **1.0** | 0.857 | 3/3 |
| [`click-context-success-callback`](tasks/click/click-context-success-callback) | context lifecycle | medium | 10 | **0.0** | **1.0** | 1.0 | 3/3 |
| [`click-regex-param-type`](tasks/click/click-regex-param-type) | parameter types | easy | 10 | **0.0** | **1.0** | 0.375 | 3/3 |
| [`click-result-assertion-helpers`](tasks/click/click-result-assertion-helpers) | testing utilities | easy | 10 | **0.0** | **1.0** | 1.0 | 2/3 |
| [`click-custom-usage-error-hints`](tasks/click/click-custom-usage-error-hints) | error reporting | easy | 8 | **0.0** | **1.0** | 0.333 | 1/3 |

- **5/5** tasks: nop 0.0 and oracle 1.0 with the exact commands from the brief; **2,434** pass-to-pass regression tests per task.
- **5 distinct behavioural axes**; max pairwise similarity **0.30**; all ideas passed the upstream novelty check (`runs/click/novelty.json`).
- Auditor (independent LLM judge): realism **5/5**, clarity **5/5** for all five.
- Packaging is **byte-identical** on rerun; **48** LLM calls recorded for offline replay.
- Full evidence: [`docs/VALIDATION.md`](docs/VALIDATION.md) · dashboard [`reports/index.html`](reports/index.html) · [`reports/metrics.json`](reports/metrics.json).

## Quick start (judges)

```bash
git clone https://github.com/shub240-del/taskforge.git && cd taskforge
make judge          # Docker only: unit tests + exact Harbor nop/oracle matrix on all 5 tasks + report
```

Or natively (Python ≥ 3.12, Docker running):

```bash
make setup          # pip install -e . ; harbor==0.25.0
make test           # verifier unit tests
make harbor         # runs, for every task:
                    #   harbor run -p tasks/click/<task> -a nop    -k 1 -o runs/... --no-delete -y   -> 0.0
                    #   harbor run -p tasks/click/<task> -a oracle -k 1 -o runs/... --no-delete -y   -> 1.0
make report         # reports/index.html
```

Regenerate everything:

```bash
make baseline                  # checkout exact commit, hermetic assets, certify the suite (2x)
make replay && make package    # offline: rebuild all packages from the recorded LLM cache (byte-identical)
GEMINI_API_KEY=... make generate   # live generation (or run relay/relay.py where the API is reachable)
```

## How it works

```
configs/click.yaml ─▶ 1 Ingest & certify baseline ─▶ 2 Repo intelligence (AST map, test map, changelog)
 ─▶ 3 Ideation (14 ideas × 9 axes) ─▶ upstream novelty guard ─▶ diversity selection
 ─▶ 4 Spec (instruction.md with R1..Rn) ─▶ 5 Reference patch (repair loop vs. full suite)
 ─▶ 6 Blind tests (Test Author never sees the patch)
 ─▶ 7 Gates: G1 F2P/P2P · G2 flake ×3 · G3 Harbor nop/oracle · G4 mutation + Red Team · G5 audit
 ─▶ 8 Byte-stable Harbor package ─▶ 9 Evidence report
```

- **Separation of powers:** Architect, Implementer, blind Test Author, Red Team and Auditor are isolated LLM roles with stated information boundaries (`taskforge/llm/prompts/`).
- **Exact reward rule** (`tests/run_tests.py`): any pass_to_pass failure → 0.0; else passed / total fail_to_pass; missing feature symbols count as failures (nop = 0.0, never null); only an environment crash yields null.
- **Anti-tamper:** the verifier restores the pristine test tree and `pyproject.toml` before scoring.
- **Hermetic tasks:** the environment ships the repo snapshot at the exact SHA (no remote, no future history) plus pinned wheels; the build verifies the SHA.
- **Resumable and replayable:** per-draft state machine; content-addressed LLM cache; a file-queue relay for sandboxes without API egress.

Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/DECISIONS.md`](docs/DECISIONS.md) ·
[`docs/MANUAL_FIXES.md`](docs/MANUAL_FIXES.md) (no generated artifact was hand-edited) ·
[`docs/MODELS_AND_AGENTS.md`](docs/MODELS_AND_AGENTS.md).

## Task package layout (Harbor v0.25)

```
tasks/click/<task>/
├── instruction.md            # the only file the evaluated agent sees
├── task.toml                 # schema 1.4; [metadata] repo, base_commit (40 chars), license, axis, gate metrics
├── environment/Dockerfile    # hermetic build of the repo at base_commit (+ repo.tar.gz, wheels/)
├── solution/solution.patch   # reference implementation
├── solution/solve.sh         # oracle: git apply
└── tests/
    ├── test.sh               # verifier entrypoint → /logs/verifier/reward.txt
    ├── run_tests.py          # restore → install hidden tests → pytest → reward
    ├── fail_to_pass.json     # feature tests
    ├── pass_to_pass.json     # 2,434 regression tests
    ├── feature/              # hidden feature tests
    ├── regression/           # pristine test snapshot (anti-tamper)
    └── plugin/               # per-node-ID outcome recorder
```

## Models & agents
Task generation: Google Gemini (`gemini-3-flash-preview`, `gemini-3.8-flash`, `gemini-3.5-flash`,
`gemini-flash-latest`, `gemini-2.5-flash`). TaskForge itself was built with Claude (Anthropic) via Claude Code.
See [`docs/MODELS_AND_AGENTS.md`](docs/MODELS_AND_AGENTS.md).

## Licence
TaskForge: MIT. Task packages redistribute pallets/click under its BSD-3-Clause licence.
