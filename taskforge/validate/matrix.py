"""Gate 1 (F2P/P2P matrix) and Gate 2 (flake check)."""
from __future__ import annotations

from ..config import RepoConfig, TaskDraft


def feature_ids(cfg: RepoConfig, outcomes: dict, feature_tests: dict[str, str]) -> list[str]:
    prefixes = tuple(f"{cfg.test_dir}/{name}::" for name in feature_tests)
    return sorted(k for k in outcomes if k.startswith(prefixes) and not k.endswith("::<collection>"))


def gate1(cfg: RepoConfig, d: TaskDraft, ex, baseline: dict) -> dict:
    """Derive F2P/P2P and check the matrix. Returns a gate report."""
    with_sol = ex.run_suite(d.solution_patch, d.feature_tests)
    if with_sol.get("crash") and not with_sol["outcomes"]:
        return {"pass": False, "stage": "solution", "error": with_sol.get("apply_error", "crash"),
                "log_tail": with_sol.get("log_tail", "")}
    o_sol = with_sol["outcomes"]
    feats = feature_ids(cfg, o_sol, d.feature_tests)
    coll_err = [k for k, v in o_sol.items() if k.endswith("::<collection>")]
    if coll_err or not feats:
        return {"pass": False, "stage": "solution", "error": f"feature tests did not collect: {coll_err}",
                "log_tail": with_sol.get("log_tail", "")}
    failing_with_sol = [t for t in feats if o_sol.get(t) != "passed"]
    regressions = [t for t in baseline["passed"] if o_sol.get(t) != "passed"]

    on_base = ex.run_suite(None, d.feature_tests)
    o_base = on_base["outcomes"]
    passing_on_base = [t for t in feats if o_base.get(t) == "passed"]

    f2p = [t for t in feats if t not in failing_with_sol and t not in passing_on_base]
    report = {
        "feature_tests_total": len(feats),
        "failing_with_solution": failing_with_sol,
        "passing_on_base": passing_on_base,
        "regressions_with_solution": regressions[:50],
        "f2p": f2p,
        "p2p_count": len(baseline["passed"]),
        "log_tail": with_sol.get("log_tail", "")[-4000:] if failing_with_sol or regressions else "",
    }
    report["pass"] = bool(f2p) and not failing_with_sol and not regressions and len(f2p) >= max(4, len(feats) // 2)
    return report


def gate2(cfg: RepoConfig, d: TaskDraft, ex, runs: int = 3) -> dict:
    """Run the solution configuration N times; F2P+P2P outcomes must be identical and green."""
    sigs, rewards = [], []
    for _ in range(runs):
        r = ex.run_suite(d.solution_patch, d.feature_tests, d.f2p, d.p2p)
        rewards.append(r["reward"])
        sigs.append(tuple(sorted((k, v) for k, v in r["outcomes"].items() if k in set(d.f2p))))
    return {"pass": len(set(sigs)) == 1 and all(x == 1.0 for x in rewards), "rewards": rewards}


def reward_of(ex, d: TaskDraft, patch: str | None) -> float | None:
    return ex.run_suite(patch, d.feature_tests, d.f2p, d.p2p)["reward"]
