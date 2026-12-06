# MASTER BUILD PROMPT — "TaskForge": An Autonomous, Self-Verifying Harbor Task Factory
### Innodata AI Hackathon · Track 1: Coding Task Factory · Submission deadline 06 Dec 2026, 11:59 PM IST

> Paste everything below this line into your coding agent (Claude Code, Codex, Cursor agent, etc.) running on a machine with **Docker running, Python ≥ 3.12, Git, Node 20+ with pnpm, CMake + a C++ compiler, and an LLM API key in env vars**. The agent should work in an empty folder that will become the public GitHub repo.

---

## 0. YOUR ROLE

You are a principal engineer who builds evaluation infrastructure for frontier-model labs (SWE-bench, Terminal-Bench, Harbor). You ship systems that are **reproducible, verifiable and auditable**, not demos. You will build, test and document **TaskForge**, an automated pipeline that reads an approved open-source repository at a pinned commit and generates **validated, containerized feature-development task packages** that conform exactly to **Harbor v0.25.x**.

Work autonomously. Do not ask me questions unless something is impossible. When a choice is open, take the most defensible engineering option, write it down in `docs/DECISIONS.md`, and continue. Commit to Git after every milestone with clear messages.

---

## 1. THE CHALLENGE — WHAT THE JUDGES REQUIRE (treat as hard constraints)

### 1.1 Track & scope
- Track: **Coding Task Factory** (Track 1).
- Build an automated pipeline that reads a supplied repository and **continuously produces feature-development task packages**.
- Tasks must be **new features or changes to existing behaviour**. **Bug fixes are out of scope.** Tasks must **not start from a modified repository**.
- Each task starts from a **real upstream commit where all existing tests pass**.
- Produce **5 substantively different tasks per repository**. Rewording or renaming is NOT variation; tasks must differ in behaviour, rules or interactions.
- Generated features must **not already exist upstream** (not at the base commit and not added later upstream).

### 1.2 Approved repositories (choose from these ONLY)
| Key | Repo | Language | Build / test |
|---|---|---|---|
| `click` | https://github.com/pallets/click | Python | `pip install -e .` → `pytest` |
| `zod` | https://github.com/colinhacks/zod | TypeScript | `pnpm install && pnpm build` → `vitest` |
| `jsoncpp` | https://github.com/open-source-parsers/jsoncpp | C++ | CMake → `ctest` |

Any other repo (incl. Django/Flask/FastAPI/React/Java/Kotlin) is forbidden. Generated tasks must use the **repo's own language, dependencies and test runner**. The pipeline itself may be any language — use **Python**.

**Priority:** `click` is the primary target (P0, must be complete and fully validated). `zod` and `jsoncpp` are P1 stretch targets that prove the architecture generalizes via adapters. Never sacrifice P0 quality for P1 breadth.

### 1.3 Base commit
- Pick a recent, stable **release tag** that builds and passes its full test suite (for click, use the latest 8.x release tag — check `git tag --sort=-creatordate | head`; verify it, do not assume).
- Record the **full 40-character SHA** as `base_commit` in every `task.toml`.

### 1.4 Harbor
- Install exactly: `pip install "harbor==0.25.*"` (pin in `requirements.lock`). Verify `harbor --version` reports 0.25.x. Read `harbor run --help` and `harbor --help` and adapt flags to what the installed CLI actually supports.
- Required validation matrix for **every** task:
  - **Nop baseline:** `harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y` → expected reward **0.0**
  - **Oracle:** `harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y` → expected reward **1.0**
- Reward rules (implement exactly):
  - any **regression** (pass_to_pass) failure → **0.0**
  - all **feature** (fail_to_pass) tests pass and no regressions → **1.0**
  - otherwise → **fraction of feature tests passing**
  - **null** reward ⇔ environment crash only (never for a normal failing run)

### 1.5 Required task package structure (one folder per task)
```
<task_id>/
├── instruction.md          # Full requirement doc. The ONLY file the evaluated AI sees.
├── task.toml               # Metadata: repo details, base_commit (40-char SHA), licensing, etc.
├── environment/
│   └── Dockerfile          # Builds the repo at the recorded commit
├── solution/
│   ├── solution.patch      # Reference implementation as a git patch
│   └── solve.sh            # Applies the patch (used by the oracle agent)
└── tests/
    ├── test.sh             # Verifier entrypoint; writes /logs/verifier/reward.txt (+ reward.json)
    ├── fail_to_pass.json   # Feature test IDs (must FAIL on base, PASS with solution)
    ├── pass_to_pass.json   # Existing regression test IDs (PASS on base AND with solution)
    ├── feature/            # New feature test files
    ├── regression/         # Pristine copies of existing test files (anti-tamper)
    └── run_tests.py        # Runner + reward computation (parses JUnit XML)
```

### 1.6 Judging criteria (optimize for these in this order)
1. **Implementation & repeatability** — judges run submissions in a standardized Docker environment; **automated pipeline reliability outweighs manual corrections**.
2. **Validity & validation evidence** — adherence to the validation matrix, test-suite integrity.
3. **Task quality & novelty** — feature realism, requirement clarity, meaningful variation.

### 1.7 Deliverables
1. Runnable source code with setup + execution instructions.
2. Sample outputs: inspectable task packages tagged to their starting commits.
3. Validation evidence: test logs, metrics, failure cases, **documented manual fixes**; **mutation testing strongly recommended**.
4. Technical explanation: design decisions, assumptions, reused components, model choices, variation strategies; **declare every coding agent and model used** (including you, the agent building this).
5. A walkthrough video showing the pipeline running end to end.
6. A solution deck (PDF ≤ 5 MB) and form text (Prototype Brief ≤ 1024 chars, Tech Stack ≤ 1024 chars).

### 1.8 Out of scope / safety
No creating or exploiting vulnerabilities, no malicious code, **no tests needing external network or real credentials**. Security-flavoured *features* (e.g. input validation, redaction of secrets in output) are fine if they are standard feature work.

---

## 2. CRITICAL HARBOR 0.25 FACTS (get these right or every task fails)

1. **Verifier sandbox mode.** In Harbor 0.25, new scaffolds default the verifier to a **separate** environment — a fresh copy of the agent image *without the agent's file changes*. For code-editing tasks that would make every agent score as if it did nothing. **Set `environment_mode = "shared"` under `[verifier]`** so the verifier sees the agent's edits. Confirm against `harbor` source/docs of the installed version.
2. **Tests location.** Harbor uploads `tests/` to `/tests/` after the agent runs. Use **absolute paths** everywhere in `test.sh`.
3. **Reward file.** Write a single number to `/logs/verifier/reward.txt`. Also write `/logs/verifier/reward.json` with labeled metrics — but **if both exist Harbor uses reward.json**, so make reward.json contain the primary key `reward` with the identical value, and verify Harbor reads it as intended. If in doubt, write only reward.txt and put diagnostics in `/logs/verifier/details.json`.
4. **Null reward.** Only an environment crash may yield null: if the repo cannot import/build or the runner itself crashes, exit non-zero **without** writing a reward file. A missing feature symbol is NOT a crash.
5. **Oracle agent** runs `solution/solve.sh`; the **nop agent** does nothing. Both must run in the same image the real agent would use.
6. `task.toml` uses `schema_version = "1.4"` with sections `[task]`, `[metadata]` (free-form), `[verifier]`, `[agent]`, `[solution]`, `[environment]`. `[task].name` must be `org/name` format.
7. Inspect the installed package (`python -c "import harbor, os; print(os.path.dirname(harbor.__file__))"`) and read the task-config models and the nop/oracle agent code before generating packages. Trust the installed code over any doc.

### Reference `task.toml` template
```toml
schema_version = "1.4"
source = "taskforge"

[task]
name = "taskforge/click-<slug>"
description = "<one-line feature summary>"
keywords = ["python", "click", "cli", "feature", "<axis>"]
authors = [{ name = "<Team name>" }]

[metadata]
repo_url = "https://github.com/pallets/click"
repo_name = "pallets/click"
base_ref = "<release tag>"
base_commit = "<FULL 40-CHAR SHA>"
language = "python"
test_runner = "pytest"
license = "BSD-3-Clause"            # upstream repo licence, verify from LICENSE file
task_license = "BSD-3-Clause"       # licence for generated task content
task_type = "feature"
variation_axis = "<axis id from taxonomy>"
difficulty = "<easy|medium|hard>"
difficulty_explanation = "<why>"
files_touched_by_reference = ["src/click/..."]
generator = "taskforge <version>"
generator_models = ["<provider/model ids>"]
mutation_kill_rate = 0.0            # filled by pipeline
fail_to_pass_count = 0
pass_to_pass_count = 0

[environment]
build_timeout_sec = 1200
cpus = 2
memory_mb = 4096
workdir = "/app/repo"

[agent]
timeout_sec = 1800

[verifier]
timeout_sec = 900
environment_mode = "shared"

[solution]
env = {}
```

---

## 3. PRODUCT VISION — WHY TASKFORGE WINS

Most teams will build "LLM writes a task, we hope it works." TaskForge is a **generate → adversarially verify → certify** factory. Every package ships with a **Certificate of Validity**: proof that tests fail on base, pass with the reference, cannot be satisfied by trivial or wrong implementations (mutation kill rate), are stable (no flakes), don't leak the solution through the instruction, and that the feature is genuinely novel versus upstream.

Headline differentiators to build and to pitch:
1. **Repo Intelligence Graph** — static analysis of the public API, internal call graph, test-to-source map and changelog, so features are grounded in real extension points rather than hallucinated.
2. **Variation Taxonomy + Diversity Engine** — tasks are sampled across explicit behavioural axes and rejected if too similar (semantic embedding similarity + touched-file Jaccard + axis coverage).
3. **Separation of Powers** — four isolated LLM roles: *Architect* (spec), *Implementer* (reference patch), *Test Author* (sees only the spec, never the patch), *Red Team* (writes plausible-but-wrong implementations). This prevents tests that merely mirror the reference implementation.
4. **Five-Gate Validation** — Docker F2P/P2P matrix → flake check (3 reruns) → Harbor nop/oracle → mutation testing (AST mutants + LLM "red team" mutants) → spec/test alignment & leakage audit.
5. **Record/Replay determinism** — every LLM call is content-hashed and cached in `cache/llm/`. Judges can rerun the **entire** pipeline offline with `--replay` (no API key) and get byte-identical packages. Validation needs only Docker + Harbor.
6. **Self-healing loop** — failures in any gate are fed back to the responsible role with the exact log excerpt, up to N repair iterations, all recorded. Manual fixes are a last resort and auto-logged to `docs/MANUAL_FIXES.md`.
7. **Difficulty calibration (stretch)** — optionally run a real agent (e.g. `claude-code` or `terminus-2` via Harbor, k=3) per task to measure solve rate and label difficulty empirically.
8. **Mission-control report** — a static HTML dashboard (`reports/index.html`) showing every task, its gates, metrics, diversity map and logs. Publish it via GitHub Pages.

---

## 4. ARCHITECTURE

```
taskforge/
├── pyproject.toml / requirements.lock
├── Makefile                      # make setup | make generate | make validate | make report | make demo
├── Dockerfile.judge              # standardized runner image: python, docker CLI, harbor 0.25.*, git
├── configs/
│   ├── click.yaml  zod.yaml  jsoncpp.yaml   # repo, tag, sha, build/test cmds, adapter, n_tasks
│   └── taxonomy.yaml                         # variation axes per repo
├── taskforge/
│   ├── cli.py                    # Typer CLI
│   ├── config.py                 # pydantic models
│   ├── llm/ (client.py, cache.py, prompts/*.md)   # LiteLLM-style provider abstraction + record/replay
│   ├── repo/ (clone.py, baseline.py, intel.py, upstream_guard.py)
│   ├── adapters/ (base.py, python_pytest.py, ts_vitest.py, cpp_ctest.py)
│   ├── ideation/ (ideate.py, diversity.py)
│   ├── authoring/ (spec.py, implement.py, tests.py, redteam.py)
│   ├── validate/ (docker_matrix.py, flake.py, harbor_matrix.py, mutation.py, audit.py)
│   ├── package/ (writer.py, templates/)   # Jinja2 templates for task.toml, Dockerfile, test.sh, solve.sh
│   ├── report/ (metrics.py, html.py)
│   └── orchestrator.py           # state machine with resumable checkpoints (runs/<run_id>/state.json)
├── tasks/                        # FINAL generated packages: tasks/click/<task_id>/...
├── runs/                         # per-run logs, harbor outputs, gate results (JSONL)
├── cache/llm/                    # recorded LLM transcripts (committed, for replay)
├── reports/                      # index.html, metrics.json, validation_matrix.csv
├── docs/ (ARCHITECTURE.md, DECISIONS.md, VALIDATION.md, MANUAL_FIXES.md, MODELS_AND_AGENTS.md, VARIATION.md)
├── submission/ (deck/, video/, form_text.md)
└── tests/                        # unit + integration tests for TaskForge itself
```

### 4.1 Adapter interface (the key abstraction)
```python
class RepoAdapter(Protocol):
    language: str
    def dockerfile(self, cfg) -> str: ...                       # build repo at base_commit
    def list_tests(self, workdir) -> list[str]: ...             # stable test IDs
    def run_tests(self, workdir, ids: list[str] | None) -> TestResults: ...  # JUnit-parsed per-ID status
    def install_feature_tests(self, src: Path, workdir: Path) -> None: ...
    def restore_regression_tests(self, snapshot: Path, workdir: Path) -> None: ...
    def mutate(self, patched_files) -> Iterator[Mutant]: ...    # language-aware mutation
    def api_surface(self, workdir) -> ApiSurface: ...           # for Repo Intelligence
```
- `python_pytest` (P0): `pytest -p no:cacheprovider --junitxml=...`; test IDs = pytest node IDs; mutation via AST operators (comparison flip, boolean negation, constant change, return-value replacement, statement deletion, branch removal) restricted to lines added by `solution.patch`.
- `ts_vitest` (P1): `pnpm vitest run --reporter=junit --outputFile=...`; mutation via simple TS-AST/regex operators on patch hunks.
- `cpp_ctest` (P1): add feature tests as a new test source registered in CMake (follow jsoncpp's existing test framework conventions in `src/test_lib_json`); `ctest --output-junit`; mutation via operator substitution on patch hunks.

---

## 5. PIPELINE STAGES (implement as resumable orchestrator steps)

### Stage 1 — Ingest & Baseline Certification
1. Shallow-fetch exactly the base commit: `git init && git fetch --depth 1 origin <sha> && git checkout <sha>`. Verify `git rev-parse HEAD == base_commit`.
2. Build the **base image** (cached, tagged `taskforge/<repo>-base:<sha12>`), pinning the base image by digest (e.g. `python:3.12-slim@sha256:...`) and installing pinned test deps (use the repo's own requirements/test constraints files if present).
3. Run the full suite 2× inside the container. **Every test must pass** (record skips). If not, reject the commit and pick the previous release tag. Save `runs/<id>/baseline.json` (all test IDs + status + durations).
4. Strip any remote/future history from the image: no `origin` remote, no tags beyond base, so an agent cannot `git log` its way to an upstream implementation.

### Stage 2 — Repo Intelligence
Build `intel.json`: public API symbols with signatures + docstrings, module dependency graph, test-file ↔ source-file mapping (via imports and coverage run of the baseline), extension points (classes designed for subclassing, decorators, `ParamType`, formatters, `Context`, shell completion, testing `CliRunner`, etc. for click), and a digest of `CHANGES.rst`/release notes. This digest is the grounding context for ideation; keep it under ~25k tokens with ranking.

### Stage 3 — Ideation with Diversity Engine
1. `configs/taxonomy.yaml` defines **behavioural variation axes**. For click, at least:
   - `A1 new-parameter-type` (a new ParamType with conversion + validation + error messages)
   - `A2 option-semantics` (new option behaviour/interaction, e.g. mutually-exclusive / dependent options, deprecation aliases)
   - `A3 output-formatting` (help/usage rendering changes, new formatter features)
   - `A4 runtime-context` (Context/invocation lifecycle, callbacks, env-var resolution rules)
   - `A5 testing-utilities` (CliRunner capabilities)
   - `A6 shell-completion` (completion behaviour)
   - `A7 error-reporting` (structured/customizable error output)
   Analogous axes for zod (new schema type, refinement/transform semantics, error-map/issue formatting, coercion rules, object/union combinators, metadata/introspection) and jsoncpp (reader options/strictness, writer formatting options, Value API, path queries, comparison/iteration, error reporting).
2. Ask the Architect for ~15 candidate features with: title, axis, user story, public API change, behaviours & edge cases, files likely touched, est. LOC (target 40–250 LOC for the reference), testability notes.
3. **Hard filters:** not a bug fix; additive/behaviour-changing feature; no network/credentials; implementable without new third-party dependencies; testable deterministically.
4. **Upstream novelty guard** (`upstream_guard.py`): in a *separate* full clone (never in the task image), search all commits after base, current `main`, docs and changelog for the feature's key symbols/phrases (`git log -S`, `git grep`, fuzzy match on changelog entries). Reject on any hit; record evidence.
5. **Diversity selection:** embed each candidate's spec summary; greedily pick 5 that (a) cover ≥ 4 distinct axes, (b) pairwise cosine similarity < 0.80, (c) predicted touched-file Jaccard < 0.5, (d) mixed difficulty (≥1 easy, ≥2 medium, ≥1 hard). Keep the remaining candidates as backups for gate failures. Save the diversity matrix for the report.

### Stage 4 — Spec Authoring (`instruction.md`)
Written by the Architect. Must be a **complete, standalone requirements document** a senior engineer could implement without seeing tests:
- Title, Background/motivation, Precise requirements (numbered, RFC-2119 MUST/SHOULD), Public API (exact signatures, names, defaults, import paths), Behaviour tables with input → output examples, Error cases with exact message format **only where tests assert it**, Constraints (no new deps, keep backward compatibility, existing tests must keep passing), Where the code lives in the repo (module hints are allowed; implementation steps are not).
- **Forbidden:** test file names, test function names, hidden fixture details, the reference patch or pseudocode of it, phrases like "the tests check".
- Every requirement gets an ID (`R1…Rn`) so tests can be traced to requirements.

### Stage 5 — Reference Implementation
Implementer agent receives the spec + relevant source files, produces a unified diff. Apply in a throwaway container from the base image, run the full existing suite (must stay green), run linters/type checks the repo uses (e.g. `ruff`, `mypy`/`pyright` if configured). Iterate with error feedback (max 4 rounds). Store as `solution/solution.patch`; `solve.sh`:
```bash
#!/bin/bash
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn /solution/solution.patch   # verify the path where Harbor mounts solution/ in 0.25
```
(Check where the installed Harbor version places `solution/` in the container and adjust.)

### Stage 6 — Test Authoring (blind to the patch)
The Test Author sees **only `instruction.md` + the base source**, never the reference patch. Produces `tests/feature/test_<slug>.py` with:
- 6–20 focused tests, each docstring-tagged with the requirement ID(s) it covers; every `R*` covered at least once.
- **Import new symbols inside test functions** (or guard with try/except → `pytest.fail`) so that on the base commit each test **fails individually** rather than crashing collection. This is essential for the nop run to score 0.0 instead of null.
- Deterministic, no network, no sleep-based timing, no dependence on test order, uses the repo's existing test idioms (e.g. `CliRunner` fixtures for click).
- Asserts behaviour, not implementation details (no asserting private attribute names unless the spec defines them).

### Stage 7 — Five-Gate Validation
**Gate 1 — Docker F2P/P2P matrix** (fast, pre-Harbor):
- base + feature tests → **every** feature test FAILS (else drop/repair that test; a test passing on base is not a F2P test).
- base + solution + feature tests → **every** feature test PASSES and **every** baseline test PASSES.
- `fail_to_pass.json` = feature test IDs; `pass_to_pass.json` = all baseline-passing test IDs (full regression suite; if runtime > 5 min, use the test files mapped to touched modules plus a fixed smoke set, and document it).
- Format: `{"tests": ["tests/feature/test_x.py::test_a", ...], "runner": "pytest", "count": N}` (document the schema in `docs/VALIDATION.md`).

**Gate 2 — Flake check:** run the solution configuration 3× (with `-p randomly` / shuffled order if available). Any non-deterministic test is repaired or removed.

**Gate 3 — Harbor matrix:** run the exact required commands for nop (expect 0.0) and oracle (expect 1.0). Parse the Harbor output directory for the reward; save raw logs to `runs/<id>/harbor/<task_id>/{nop,oracle}/`. Any mismatch → diagnose (path issues, verifier mode, permissions) and repair the packaging template, then re-run all tasks.

**Gate 4 — Mutation testing (test-suite strength):**
- *Mechanical mutants:* AST mutations limited to lines the reference patch adds; apply each mutant on top of the solution and run feature tests. Killed = at least one feature test fails.
- *Red-team mutants:* the Red Team LLM writes 3 plausible-but-wrong implementations from the spec (e.g. off-by-one, ignores an edge case, wrong error type). These must score < 1.0.
- Require mechanical kill rate ≥ 80% and 100% red-team detection; otherwise send surviving mutants back to the Test Author to strengthen tests (max 3 rounds). Record score in `task.toml` metadata and the report.
- Partial-credit sanity: a mutant that breaks one requirement should get a reward strictly between 0 and 1 when it doesn't cause regressions — show at least one such example per repo in the report.

**Gate 5 — Audit (LLM-as-judge + static checks):**
- *Leakage check:* instruction.md must not contain test names, file paths under `tests/feature`, or n-gram overlap > threshold with the patch.
- *Alignment check:* every test traces to a requirement; every requirement is tested; no test asserts behaviour the spec doesn't define (ambiguity → fix spec or test).
- *Realism check:* score 1–5 on "would an upstream maintainer plausibly accept this feature?"; reject < 3.
- *Anti-cheat check:* the agent cannot pass by editing tests — `test.sh` restores pristine regression tests from `/tests/regression/` and installs feature tests from `/tests/feature/` before running.

### Stage 8 — Packaging
Render templates with Jinja2; files must be byte-stable across runs (sorted keys, no timestamps inside packages; put timestamps in `runs/`). Run `harbor`'s own task validation command if the installed CLI provides one (check `harbor tasks --help`).

**Dockerfile template (click):**
```dockerfile
FROM python:3.12-slim@sha256:<pinned-digest>
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app/repo
ARG BASE_COMMIT=<FULL_SHA>
RUN git init -q . && git remote add origin https://github.com/pallets/click.git \
 && git fetch -q --depth 1 origin ${BASE_COMMIT} && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "${BASE_COMMIT}" \
 && git remote remove origin
RUN pip install --no-cache-dir -e . && pip install --no-cache-dir <pinned test deps: pytest==X ...>
RUN git config --global user.email agent@example.com && git config --global user.name agent
```
Tests must run with the network disabled at verify time (all deps baked into the image).

**`tests/test.sh` contract:**
```bash
#!/bin/bash
set -uo pipefail
mkdir -p /logs/verifier
cd /app/repo || exit 2                         # crash → no reward → null
python3 /tests/run_tests.py \
  --repo /app/repo --f2p /tests/fail_to_pass.json --p2p /tests/pass_to_pass.json \
  --feature-dir /tests/feature --regression-dir /tests/regression \
  --out /logs/verifier
```
`run_tests.py`: restore regression files → copy feature tests in → run pytest once with `--junitxml` over F2P ∪ P2P IDs → parse per-ID results (IDs missing from the XML count as failed) → if the runner could not execute at all (import of the package itself fails, pytest exit code 3/4, no XML), exit non-zero without a reward file → else compute reward per §1.4 and write `reward.txt` + a details JSON (passed/failed lists, regression failures, reward).

### Stage 9 — Report & Evidence
Generate `reports/metrics.json`, `reports/validation_matrix.csv` (task × gate), and `reports/index.html` (single self-contained file, no external deps): overview KPIs (tasks generated / certified, nop=0.0 rate, oracle=1.0 rate, mean mutation kill rate, mean repair iterations, LLM cost and wall time), per-task cards (axis, difficulty, requirement count, F2P/P2P counts, gates with links to logs), diversity heatmap, and a "Failure Gallery" of rejected candidates and why (upstream duplicate, flaky, low realism, survived mutants). Failure cases are evidence of rigor — show them.

---

## 6. CLI & REPRODUCIBILITY

```
taskforge baseline  --repo click                  # Stage 1
taskforge generate  --repo click --n 5 [--seed 7] [--replay|--record]
taskforge validate  --repo click [--task <id>]    # Gates 1–5, no LLM needed except Gate 5 (replayable)
taskforge harbor    --repo click                  # exact nop/oracle commands, parses rewards
taskforge report
taskforge all       --repo click --n 5            # end-to-end, resumable
```
- `make judge` builds `Dockerfile.judge` and runs `taskforge validate` + `taskforge harbor` against the committed `tasks/` using the host Docker socket (document `-v /var/run/docker.sock:/var/run/docker.sock`).
- `--replay` uses `cache/llm/` so the full generation reproduces offline. Commit the cache.
- Every run writes `runs/<run_id>/manifest.json`: git SHA of TaskForge, config hash, model IDs, seed, Harbor version, Docker version, durations, token usage.
- Unit tests for TaskForge (`pytest tests/`): reward computation edge cases (all pass, partial, regression, crash/no XML, missing IDs), JUnit parsing, diversity selection, leakage detector, template rendering byte-stability. Add GitHub Actions CI running unit tests + one end-to-end task validation.

---

## 7. LLM USAGE POLICY
- Provider abstraction with env-configurable models. Default: a strong reasoning model for Architect/Test Author/Red Team, a fast model for audits. Declare exact model IDs in `docs/MODELS_AND_AGENTS.md`, plus the coding agent used to build TaskForge itself.
- Structured outputs (JSON schema / pydantic) for every role; retry on schema failure.
- Prompts live in `taskforge/llm/prompts/*.md`, versioned, with the role's information boundary stated at the top (e.g. "You will never see the reference implementation").
- Temperature 0 where supported; content-hash cache key = model + prompt version + inputs.
- Budget guard: abort a candidate after configurable token/cost limits.

---

## 8. EXECUTION PLAN — TIME-BOXED (deadline 11:59 PM IST today; protect the submission)

Work in this order and **commit + push at every checkpoint**. If a stage overruns, cut scope from the bottom of the list, never from validation.

| # | Timebox | Milestone (Definition of Done) |
|---|---|---|
| M1 | 25 min | Repo scaffold, CLI skeleton, configs, Harbor 0.25 installed & inspected; click base tag chosen, baseline 100% green in Docker; `DECISIONS.md` started. |
| M2 | 35 min | Packaging templates + `run_tests.py` + one **hand-seeded smoke task** proving nop=0.0 and oracle=1.0 through real Harbor commands. (Proves the contract before automating.) |
| M3 | 60 min | LLM roles, record/replay cache, ideation + diversity + upstream guard, spec/impl/test authoring; 5 click tasks generated. |
| M4 | 45 min | Gates 1–4 automated; all 5 click tasks certified (nop 0.0 / oracle 1.0 / mutation ≥ 80%). Self-healing loop working. |
| M5 | 25 min | Gate 5 audit, HTML report, docs (ARCHITECTURE, VALIDATION, VARIATION, MODELS_AND_AGENTS, MANUAL_FIXES), README quick-start. |
| M6 | 20 min | Deck PDF + video script + form text (Section 9). |
| M7 | remaining | P1: zod adapter (then jsoncpp) generating ≥ 1–5 tasks each; difficulty calibration with a real agent. Only if M1–M6 are done. |

The human will need ~45 minutes at the end to record the video, upload it, and fill out the form — **stop all engineering at 11:00 PM IST** at the latest and hand over.

---

## 9. SUBMISSION ASSETS (generate these into `submission/`)

### 9.1 Solution deck (`submission/deck/TaskForge_Deck.pdf`, ≤ 5 MB, 10–12 slides, 16:9)
Follow the hackathon template's sections if available (title/team, problem, solution, architecture, tech stack, demo, results, impact, future scope). Build from HTML/Markdown (e.g. Marp or reveal.js → PDF) or python-pptx → PDF. Clean, dark-on-light, one idea per slide, real numbers from `reports/metrics.json`.
1. **Title** — TaskForge: the self-verifying task factory for AI coding evals. Team name, track.
2. **Problem** — Hand-authoring SWE tasks is slow, leaky and unverifiable; bad tests reward wrong code.
3. **Our answer** — Generate → adversarially verify → certify. One command, Harbor-native packages.
4. **Architecture** — pipeline diagram (Ingest → Intel → Ideate/Diversity → Spec → Impl → Blind Tests → 5 Gates → Package → Report).
5. **Separation of powers** — Architect / Implementer / Blind Test Author / Red Team, plus information boundaries.
6. **Five-Gate Validation** — F2P/P2P, flake, Harbor nop/oracle, mutation, audit; certificate per task.
7. **Variation strategy** — taxonomy axes, diversity heatmap, 5 tasks across ≥ 4 axes.
8. **Results** — table of the 5 click tasks: axis, difficulty, #reqs, F2P/P2P, nop, oracle, kill rate.
9. **Repeatability** — record/replay, pinned digests, judge Dockerfile, CI, byte-stable packages.
10. **Sample task walkthrough** — instruction excerpt + test excerpt + reward breakdown on a red-team mutant (partial credit).
11. **Tech stack & models declared.**
12. **Impact & roadmap** — multi-repo adapters (zod/jsoncpp), empirical difficulty calibration, continuous generation on new releases, dataset publishing to the Harbor registry.

### 9.2 Demo video script (`submission/video/SCRIPT.md`, target 4–5 min)
- 0:00–0:20 Hook: "Every task here comes with proof it's valid."
- 0:20–0:50 Problem + architecture slide.
- 0:50–2:30 Live terminal: `make judge` or `taskforge all --repo click --n 5 --replay` (sped up), showing stages, a gate failing and self-healing, then the actual Harbor nop (0.0) and oracle (1.0) commands for one task.
- 2:30–3:30 Open one package: instruction.md, task.toml with base_commit, tests JSONs, Dockerfile; show a red-team mutant getting partial credit.
- 3:30–4:20 HTML report: KPIs, diversity heatmap, failure gallery.
- 4:20–4:45 Repeatability + roadmap + close.
Also produce `submission/video/record_demo.sh` that runs the demo commands with pauses and clear section banners (and optional `asciinema rec` instructions), so recording is one take.

### 9.3 Form text (`submission/form_text.md`), each field **≤ 1024 characters** (count them programmatically and print the counts)
- **Challenge:** Coding Task Factory
- **Prototype Brief** (draft; update the numbers from real metrics):
  > TaskForge is an autonomous, self-verifying factory that turns an approved repo (pallets/click at a pinned release SHA) into Harbor v0.25 feature-development task packages. It grounds feature ideas in a static "repo intelligence" map, samples them across a behavioural variation taxonomy, and rejects near-duplicates and anything already upstream. Four isolated LLM roles (Architect, Implementer, blind Test Author, Red Team) write the spec, the reference patch, and the tests, and try to break them. Every task passes five gates: F2P/P2P Docker matrix, flake reruns, Harbor nop=0.0 / oracle=1.0, mutation testing (AST plus red-team mutants), and a leakage/alignment audit. The result is 5 certified, diverse tasks with full logs, an HTML evidence dashboard, and record/replay determinism, so judges can regenerate everything offline with one command.
- **Technology Stack** (draft):
  > Python 3.12, Typer CLI, Pydantic, Jinja2; Harbor 0.25.x (nop/oracle agents, task.toml schema 1.4); Docker (pinned image digests); Git; pytest + JUnit XML (click), with adapters for vitest/pnpm (zod) and CMake/ctest (jsoncpp); Python AST-based mutation engine; LLM provider abstraction with content-hash record/replay cache (models declared in docs); sentence-embedding diversity scoring; GitHub Actions CI; static HTML/JS evidence dashboard; Marp for the deck; asciinema/OBS for the demo.
- **GitHub Public Repository Link:** the pushed repo URL.
- **Demo Video Link:** placeholder for the YouTube (unlisted) / Google Drive link.

### 9.4 README.md (judges read this first)
One-paragraph pitch → 60-second quick start (`make setup && make judge`) → full pipeline run → repo layout → links to the task packages, the report, docs, deck and video → a validation results table → models & agents declaration → licence.

---

## 10. QUALITY BAR — FINAL ACCEPTANCE CHECKLIST (verify each item and paste the evidence into `docs/VALIDATION.md`)
- [ ] `harbor --version` = 0.25.x, pinned.
- [ ] 5 click tasks in `tasks/click/`, each with all required files, full 40-char `base_commit`, licence fields.
- [ ] For each task: real Harbor nop = **0.0** and oracle = **1.0** (raw logs committed).
- [ ] Every F2P test fails on base and passes with the solution; every P2P passes in both states.
- [ ] Flake check: 3/3 identical results.
- [ ] Mutation kill rate ≥ 80% per task; all red-team mutants score < 1.0; at least one partial-credit example shown.
- [ ] No bug-fix tasks; upstream-novelty evidence recorded for each task.
- [ ] 5 tasks span ≥ 4 variation axes; pairwise similarity < 0.80 (matrix in report).
- [ ] instruction.md leakage audit passes; every requirement is tested and every test traces to a requirement.
- [ ] No network or credentials needed by any test; verifier runs with no network.
- [ ] `--replay` regenerates byte-identical packages offline.
- [ ] `make judge` works from a fresh clone on a machine with Docker only.
- [ ] Unit tests + CI green.
- [ ] Manual fixes (if any) listed in `MANUAL_FIXES.md` with reason and the pipeline improvement that would remove them.
- [ ] Models and coding agents declared.
- [ ] Deck PDF < 5 MB, video script + record script, form text with character counts.
- [ ] Everything committed and pushed to a **public** GitHub repo; tag the release `v1.0-submission`.

Begin with M1 now. After each milestone, print a short status: what's done, the evidence (commands + rewards), what's next, and time remaining.
