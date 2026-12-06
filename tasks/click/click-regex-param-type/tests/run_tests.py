#!/usr/bin/env python3
"""TaskForge verifier for pytest-based tasks (stdlib only).

Steps
1. Restore protected files (the whole original ``tests/`` tree and
   ``pyproject.toml``) from the pristine snapshot shipped in /tests/regression,
   deleting anything the agent added under ``tests/``. This makes tampering
   with regression tests pointless.
2. Copy the hidden feature tests into the repository's test directory.
3. Run pytest once over the repo with a tiny reporting plugin that records the
   exact outcome of every node ID (collection errors included).
4. Compute the reward:
     any pass_to_pass test not passing  -> 0.0
     otherwise                          -> passed_f2p / total_f2p
   A missing node ID (e.g. the feature test file failed to import on the base
   commit) counts as a failure, NOT as a crash.
5. Only a real environment crash (package import fails, pytest cannot start,
   no report written, nothing collected) exits non-zero without a reward file,
   which Harbor records as a null reward.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path


def load_ids(path: Path) -> list[str]:
    data = json.loads(path.read_text())
    return list(data["tests"] if isinstance(data, dict) else data)


def restore_protected(repo: Path, regression_dir: Path) -> None:
    snap = regression_dir / "tests_snapshot.tar.gz"
    tests_dir = repo / "tests"
    if tests_dir.exists():
        shutil.rmtree(tests_dir)
    with tarfile.open(snap) as tf:
        tf.extractall(repo, filter="data")
    for name in ("pyproject.toml",):
        src = regression_dir / name
        if src.exists():
            shutil.copy2(src, repo / name)


def install_feature_tests(repo: Path, feature_dir: Path) -> None:
    for f in sorted(feature_dir.glob("*.py")):
        shutil.copy2(f, repo / "tests" / f.name)


def crash(msg: str, out: Path) -> None:
    (out / "details.json").write_text(json.dumps({"crash": msg}, indent=2))
    print(f"[taskforge] ENVIRONMENT CRASH: {msg}", file=sys.stderr)
    sys.exit(3)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--f2p", type=Path, required=True)
    ap.add_argument("--p2p", type=Path, required=True)
    ap.add_argument("--feature-dir", type=Path, required=True)
    ap.add_argument("--regression-dir", type=Path, required=True)
    ap.add_argument("--plugin-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--package", default="click")
    ap.add_argument("--only-feature", action="store_true",
                    help="(pipeline-internal, used for fast mutation testing) run only feature tests")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    f2p, p2p = load_ids(a.f2p), load_ids(a.p2p)
    restore_protected(a.repo, a.regression_dir)
    install_feature_tests(a.repo, a.feature_dir)

    # Sanity: the package itself must import, otherwise the environment is broken.
    chk = subprocess.run([sys.executable, "-c", f"import {a.package}"], cwd=a.repo,
                         capture_output=True, text=True)
    if chk.returncode != 0:
        # An agent can break the import; that is a failed attempt, not a crash,
        # as long as pytest itself still runs. We let pytest decide below.
        print(chk.stderr[-2000:], file=sys.stderr)

    report = a.out / "pytest_outcomes.json"
    if report.exists():
        report.unlink()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(a.plugin_dir) + os.pathsep + env.get("PYTHONPATH", "")
    env["TASKFORGE_REPORT"] = str(report)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [sys.executable, "-m", "pytest", "-p", "taskforge_report", "-p", "no:cacheprovider",
           "--continue-on-collection-errors", "-q", "-rfE", "--tb=short"]
    if a.only_feature:
        cmd += [f"tests/{f.name}" for f in sorted(a.feature_dir.glob("*.py"))]
    else:
        cmd += ["tests"]
    proc = subprocess.run(cmd, cwd=a.repo, env=env, capture_output=True, text=True)
    (a.out / "pytest_stdout.txt").write_text(proc.stdout[-200000:] + "\n--- stderr ---\n" + proc.stderr[-50000:])
    if proc.returncode not in (0, 1, 2) or not report.exists():
        crash(f"pytest exit code {proc.returncode}, report written={report.exists()}", a.out)
    outcomes: dict[str, str] = json.loads(report.read_text())["outcomes"]
    if not outcomes:
        crash("pytest collected no tests at all", a.out)

    def ok(nid: str) -> bool:
        return outcomes.get(nid) == "passed"

    f2p_passed = [t for t in f2p if ok(t)]
    p2p_failed = [t for t in p2p if not ok(t)]
    if p2p_failed:
        reward = 0.0
    else:
        reward = round(len(f2p_passed) / len(f2p), 4) if f2p else 0.0

    details = {
        "reward": reward,
        "f2p_total": len(f2p),
        "f2p_passed": len(f2p_passed),
        "f2p_failed_ids": [t for t in f2p if not ok(t)],
        "p2p_total": len(p2p),
        "p2p_failed": len(p2p_failed),
        "p2p_failed_ids": p2p_failed[:200],
        "pytest_exit_code": proc.returncode,
    }
    (a.out / "details.json").write_text(json.dumps(details, indent=2))
    (a.out / "reward.txt").write_text(f"{reward}\n")
    print(f"[taskforge] reward={reward} f2p={len(f2p_passed)}/{len(f2p)} p2p_failed={len(p2p_failed)}")


if __name__ == "__main__":
    main()
