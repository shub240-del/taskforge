# Validation evidence

Repository **pallets/click** @ `8.5.1` · base_commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` · Harbor `0.25.0`

## Validation matrix (required commands)

| Task | Axis | Difficulty | #Req | F2P | P2P | `nop` reward (expect 0.0) | `oracle` reward (expect 1.0) |
|---|---|---|---|---|---|---|---|
| `click-context-success-callback` | A4-context-lifecycle | medium | 10 | 10 | 2434 | **0.0** ✅ | **1.0** ✅ |
| `click-custom-usage-error-hints` | A7-error-reporting | easy | 9 | 8 | 2434 | **0.0** ✅ | **1.0** ✅ |
| `click-mutually-exclusive-options` | A2-option-semantics | medium | 10 | 9 | 2434 | **0.0** ✅ | **1.0** ✅ |
| `click-regex-param-type` | A1-param-type | easy | 10 | 10 | 2434 | **0.0** ✅ | **1.0** ✅ |
| `click-result-assertion-helpers` | A5-testing-utilities | easy | 8 | 10 | 2434 | **0.0** ✅ | **1.0** ✅ |

Exact commands executed (raw logs in `runs/click/harbor/<task>/<agent>/`):

```
harbor run -p tasks/click/click-context-success-callback -a nop -k 1 -o runs/click/harbor/click-context-success-callback/nop --no-delete -y
harbor run -p tasks/click/click-context-success-callback -a oracle -k 1 -o runs/click/harbor/click-context-success-callback/oracle --no-delete -y
harbor run -p tasks/click/click-custom-usage-error-hints -a nop -k 1 -o runs/click/harbor/click-custom-usage-error-hints/nop --no-delete -y
harbor run -p tasks/click/click-custom-usage-error-hints -a oracle -k 1 -o runs/click/harbor/click-custom-usage-error-hints/oracle --no-delete -y
harbor run -p tasks/click/click-mutually-exclusive-options -a nop -k 1 -o runs/click/harbor/click-mutually-exclusive-options/nop --no-delete -y
harbor run -p tasks/click/click-mutually-exclusive-options -a oracle -k 1 -o runs/click/harbor/click-mutually-exclusive-options/oracle --no-delete -y
harbor run -p tasks/click/click-regex-param-type -a nop -k 1 -o runs/click/harbor/click-regex-param-type/nop --no-delete -y
harbor run -p tasks/click/click-regex-param-type -a oracle -k 1 -o runs/click/harbor/click-regex-param-type/oracle --no-delete -y
harbor run -p tasks/click/click-result-assertion-helpers -a nop -k 1 -o runs/click/harbor/click-result-assertion-helpers/nop --no-delete -y
harbor run -p tasks/click/click-result-assertion-helpers -a oracle -k 1 -o runs/click/harbor/click-result-assertion-helpers/oracle --no-delete -y
```

## Test-suite strength

| Task | Gate 1 F2P/P2P | Gate 2 flake | Mutation kill rate (AST mutants on added lines) | Red-team variants caught | Red-team rewards | Realism / clarity (audit) |
|---|---|---|---|---|---|---|
| `click-context-success-callback` | pass | 3/3 | 1.0 (2 mutants) | 3/3 | [0.8, 0.9, 0.9] | 5 / 5 |
| `click-custom-usage-error-hints` | pass | 3/3 | 0.333 (6 mutants) | 1/3 | [1.0, 0.875, 1.0] | 5 / 5 |
| `click-mutually-exclusive-options` | pass | 3/3 | 0.857 (14 mutants) | 3/3 | [0.4444, 0.4444, 0.5556] | 5 / 5 |
| `click-regex-param-type` | pass | 3/3 | 0.375 (8 mutants) | 3/3 | [0.9, 0.9, 0.9] | 5 / 5 |
| `click-result-assertion-helpers` | pass | 3/3 | 1.0 (11 mutants) | 2/3 | [0.9, 0.8, 1.0] | 5 / 5 |

Mean mutation kill rate: **0.713**. Red-team rewards between 0 and 1 show partial credit working (e.g. `mutually-exclusive-options`: 0.44–0.56).

**Honest weak spots.** `custom-usage-error-hints` (kill rate 0.333, 2 of 3 red-team variants scored 1.0) and `regex-param-type` (kill rate 0.375) passed all required gates. Their automatic hardening round did not produce a test module that also kept Gate 1 green, so the original tests were kept and the weakness is reported here rather than hidden. Raising the hardening budget (more rounds) is the next improvement.

## Baseline certification

Full suite at base_commit: **2434 passed, 0 failed**, two identical runs (`work/click/assets-*/baseline.json`). Every one of these tests is a pass_to_pass test in every task.

## Verifier unit tests
`pytest tests/`: 9 passed. Covers: full solution = 1.0, nop = 0.0 (not null) even when the new symbol is missing, partial credit = 0.5, regression = 0.0, top-level import error counts as failure, tampered regression tests restored, mutation diff parsing, diversity axis coverage, JSON repair.

## Reproducibility
- `taskforge package` rerun → **byte-identical** task tree (sha256 of all files `9aad8a09…dbca1`).
- All 48 LLM calls recorded in `cache/llm/`; `taskforge generate --mode replay` needs no network or key.
- Hermetic image build: repo snapshot plus pinned wheels, `git rev-parse HEAD` verified during build.

## Pipeline funnel and failure cases

14 ideas → 14 novel (upstream guard) → 11 drafts attempted → **5 certified**, 2 failed and logged, 4 still in progress when generation stopped.

- `help-option-groups`: reference implementation kept breaking `test_formatting.py::test_global_show_default` and `test_info_dict.py`; rejected after 3 repair rounds.
- `choice-help-dict`: broke `test_info_dict.py::test_parameter[Choice ParamType]` (info-dict schema change); rejected after 3 rounds.
- Every certified task needed 0 to 3 automatic test-repair rounds (e.g. `mutually-exclusive-options` took 3: collection error, over-specified assertions, then the Implementer re-checked the spec).

## Environment caveat (transparent)
Docker Hub was blocked in the build sandbox (organization egress policy), so the Harbor runs above used a local stand-in image tagged `python:3.12-bookworm` (Ubuntu 24.04 rootfs, Python 3.12.3, git 2.43, pip). The task Dockerfile is unchanged and uses only `tar`, `git`, `pip` and `python3` from the official image. Judges re-run with `make judge`.
