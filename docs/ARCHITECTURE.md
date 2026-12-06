# Architecture

```
            ┌──────────── configs/click.yaml (repo, tag, 40-char SHA, pins) ────────────┐
            ▼                                                                            │
 Stage 1  Ingest & baseline ── shallow fetch exactly base_commit → hermetic assets     │
          (repo.tar.gz, wheels/, tests snapshot) → full suite 2× → baseline.json          │
 Stage 2  Repo intelligence ── AST outline of public API, test↔module map, changelog     │
 Stage 3  Ideation ── Architect proposes 14 candidates across 9 behavioural axes          │
          → upstream novelty guard (new identifiers vs upstream main)                     │
          → diversity engine (TF-IDF + file Jaccard, axis-first max-min selection)        │
 Stage 4  Spec ── Architect writes instruction.md with requirement IDs R1..Rn             │
 Stage 5  Reference impl ── Implementer search/replace edits → git patch → full suite     │
          must stay green, else repair loop (≤3 rounds) with exact regression log          │
 Stage 6  Blind tests ── Test Author sees only spec + original source                     │
 Stage 7  Gates                                                                           │
   G1  F2P/P2P matrix: every feature test fails on base and passes with patch; P2P green   │
       (repair loop ≤4 rounds; after 2 failed rounds the Implementer re-checks the spec)    │
   G2  Flake: 3 identical green runs                                                      │
   G3  Harbor: `harbor run … -a nop` = 0.0, `-a oracle` = 1.0 (exact commands)            │
   G4  Mutation: AST mutants on added lines + 3 Red Team wrong implementations;           │
       one hardening round if kill rate < 0.8 or a red-team variant scores 1.0              │
   G5  Audit: LLM judge (untested requirements, over-specified tests, realism, clarity)     │
       + static leakage check of instruction.md                                            │
 Stage 8  Package ── byte-stable Harbor v0.25 task dir                                     │
 Stage 9  Report ── reports/index.html, metrics.json, validation_matrix.csv               │
```

**Resumable**: per-draft state machine in `runs/click/state.json`; every LLM answer cached in `cache/llm/`.
A cache miss parks the draft (`PendingLLM`); the run exits with code 75; the relay answers; rerun resumes.

**Adapters**: execution is isolated behind `LocalExecutor` (fast inner loop) and `DockerExecutor` (exact
task image, network off). Both run the *packaged* `run_tests.py`, so validation logic equals what Harbor runs.
zod (vitest) and jsoncpp (ctest) adapters plug in at `configs/<repo>.yaml` + a `run_tests` template per language.
