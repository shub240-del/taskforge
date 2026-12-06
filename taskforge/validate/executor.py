"""Execution backends. Both run the *packaged* verifier (run_tests.py) so the
validation logic is byte-identical to what Harbor runs.

LocalExecutor  – fast inner loop on the host (venv + repo copy). Used for
                 ideation-time checks and mutation testing.
DockerExecutor – runs inside the exact task image (network disabled). Used for
                 certification gates; Harbor itself is Gate 3.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ..config import ROOT, RepoConfig
from ..util import log, run

TEMPLATES = ROOT / "taskforge" / "package" / "templates"


def _stage_tests_dir(cfg: RepoConfig, dst: Path, feature_tests: dict[str, str],
                     f2p: list[str], p2p: list[str]) -> None:
    """Lay out a /tests directory exactly like a task package's tests/."""
    tpl = TEMPLATES / cfg.language
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(tpl / "run_tests.py", dst / "run_tests.py")
    plug = dst / "plugin"
    plug.mkdir(exist_ok=True)
    shutil.copy2(tpl / "taskforge_report.py", plug / "taskforge_report.py")
    reg = dst / "regression"
    reg.mkdir(exist_ok=True)
    shutil.copy2(cfg.assets / "tests_snapshot.tar.gz", reg / "tests_snapshot.tar.gz")
    for f in cfg.protected_files:
        shutil.copy2(cfg.assets / Path(f).name, reg / Path(f).name)
    feat = dst / "feature"
    feat.mkdir(exist_ok=True)
    for name, src in feature_tests.items():
        (feat / name).write_text(src)
    (dst / "fail_to_pass.json").write_text(json.dumps({"tests": f2p}))
    (dst / "pass_to_pass.json").write_text(json.dumps({"tests": p2p}))


def _collect(out: Path) -> dict:
    res: dict = {"crash": False}
    if (out / "pytest_outcomes.json").exists():
        res["outcomes"] = json.loads((out / "pytest_outcomes.json").read_text())["outcomes"]
    else:
        res["outcomes"] = {}
    if (out / "reward.txt").exists():
        res["reward"] = float((out / "reward.txt").read_text())
    else:
        res["reward"] = None
        res["crash"] = True
    if (out / "details.json").exists():
        res["details"] = json.loads((out / "details.json").read_text())
    if (out / "pytest_stdout.txt").exists():
        txt = (out / "pytest_stdout.txt").read_text()
        # keep the informative part: from the first ERRORS/FAILURES banner (else the tail)
        idx = min([i for i in (txt.find("= ERRORS ="), txt.find("= FAILURES =")) if i >= 0], default=-1)
        res["log_tail"] = txt[max(0, idx - 200):][:7000] if idx >= 0 else txt[-6000:]
    return res


class LocalExecutor:
    name = "local"

    def __init__(self, cfg: RepoConfig):
        self.cfg = cfg
        self.venv = cfg.work / "venv"
        if not (self.venv / "bin" / "python").exists():
            run([sys.executable, "-m", "venv", str(self.venv)])
            run([str(self.venv / "bin" / "pip"), "install", "-q", "--no-index",
                 "--find-links", str(cfg.assets / "wheels"), *cfg.test_requirements,
                 *cfg.build_requirements], timeout=600)
            # Install the base package once (non-editable) so distribution metadata exists;
            # each run imports the code under test from its own copy via PYTHONPATH, which
            # makes runs independent and safe to execute in parallel.
            run([str(self.venv / "bin" / "pip"), "install", "-q", "--no-index", "--no-deps",
                 "--no-build-isolation", str(cfg.work / "base")], timeout=600)
        self.py = str(self.venv / "bin" / "python")

    def run_suite(self, patch: str | None, feature_tests: dict[str, str],
                  f2p: list[str] | None = None, p2p: list[str] | None = None,
                  only_feature: bool = False) -> dict:
        with tempfile.TemporaryDirectory(prefix="tf-") as td:
            td = Path(td)
            repo = td / "repo"
            shutil.copytree(self.cfg.work / "base", repo, symlinks=True)
            if patch:
                p = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=repo,
                                   input=patch, text=True, capture_output=True)
                if p.returncode != 0:
                    return {"crash": True, "reward": None, "outcomes": {},
                            "apply_error": p.stderr[-3000:]}
            tests = td / "tests"
            _stage_tests_dir(self.cfg, tests, feature_tests, f2p or [], p2p or [])
            out = td / "out"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(repo / "src")
            extra = ["--only-feature"] if only_feature else []
            subprocess.run([self.py, str(tests / "run_tests.py"), "--repo", str(repo),
                            "--f2p", str(tests / "fail_to_pass.json"),
                            "--p2p", str(tests / "pass_to_pass.json"),
                            "--feature-dir", str(tests / "feature"),
                            "--regression-dir", str(tests / "regression"),
                            "--plugin-dir", str(tests / "plugin"),
                            "--out", str(out), "--package", self.cfg.package, *extra],
                           env=env, capture_output=True, text=True, timeout=900)
            return _collect(out)


class DockerExecutor:
    name = "docker"

    def __init__(self, cfg: RepoConfig, image: str):
        self.cfg = cfg
        self.image = image

    @staticmethod
    def build(cfg: RepoConfig, env_dir: Path, tag: str) -> str:
        log(f"docker build {tag}")
        run(["docker", "build", "-q", "-t", tag, str(env_dir)], timeout=1800)
        return tag

    def run_suite(self, patch: str | None, feature_tests: dict[str, str],
                  f2p: list[str] | None = None, p2p: list[str] | None = None) -> dict:
        with tempfile.TemporaryDirectory(prefix="tfd-") as td:
            td = Path(td)
            tests = td / "tests"
            _stage_tests_dir(self.cfg, tests, feature_tests, f2p or [], p2p or [])
            sol = td / "solution"
            sol.mkdir()
            (sol / "solution.patch").write_text(patch or "")
            out = td / "out"
            out.mkdir()
            apply = "git apply --whitespace=nowarn /solution/solution.patch && " if patch else ""
            script = (f"cd /app/repo && {apply}python3 /tests/run_tests.py --repo /app/repo "
                      "--f2p /tests/fail_to_pass.json --p2p /tests/pass_to_pass.json "
                      "--feature-dir /tests/feature --regression-dir /tests/regression "
                      f"--plugin-dir /tests/plugin --out /logs/verifier --package {self.cfg.package}")
            p = subprocess.run(["docker", "run", "--rm", "--network", "none",
                                "-v", f"{tests}:/tests:ro", "-v", f"{sol}:/solution:ro",
                                "-v", f"{out}:/logs/verifier", self.image, "bash", "-c", script],
                               capture_output=True, text=True, timeout=1800)
            res = _collect(out)
            if p.returncode != 0 and res["reward"] is None:
                res["apply_error"] = p.stderr[-3000:]
            return res
