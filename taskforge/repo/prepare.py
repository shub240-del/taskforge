"""Stage 1: ingest the repository at the pinned commit and certify the baseline.

Produces content-addressed build assets shared by every task package:
  repo.tar.gz          shallow checkout of exactly base_commit, .git included,
                       remote removed (agents cannot reach future upstream history)
  wheels/              exact test/build dependencies (offline, hermetic builds)
  tests_snapshot.tar.gz  pristine copy of the test tree (anti-tamper restore)
  pyproject.toml       pristine copy of protected config
  baseline.json        every test node ID with its outcome at base_commit
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from ..config import RepoConfig
from ..util import log, run


def checkout(cfg: RepoConfig) -> Path:
    """Shallow-fetch exactly base_commit into work/<key>/base (idempotent)."""
    dst = cfg.work / "base"
    if (dst / ".git").exists():
        head = run(["git", "rev-parse", "HEAD"], cwd=dst).stdout.strip()
        if head == cfg.base_commit:
            return dst
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-q", "."], cwd=dst)
    run(["git", "remote", "add", "origin", cfg.repo_url], cwd=dst)
    run(["git", "fetch", "-q", "--depth", "1", "origin", cfg.base_commit], cwd=dst, timeout=600)
    run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=dst)
    head = run(["git", "rev-parse", "HEAD"], cwd=dst).stdout.strip()
    if head != cfg.base_commit:
        raise RuntimeError(f"checked out {head}, expected {cfg.base_commit}")
    run(["git", "remote", "remove", "origin"], cwd=dst)
    log(f"checked out {cfg.repo_name}@{cfg.base_commit[:12]} ({cfg.base_ref})")
    return dst


def _tar_dir(src: Path, arcname: str, out: Path, mtime: int) -> None:
    def norm(ti: tarfile.TarInfo) -> tarfile.TarInfo:
        ti.uid = ti.gid = 0
        ti.uname = ti.gname = "root"
        ti.mtime = mtime  # fixed (commit time) for reproducibility; must be >= 1980 for wheels
        if "__pycache__" in ti.name or ti.name.endswith(".pyc"):
            return None  # type: ignore[return-value]
        return ti

    with tarfile.open(out, "w:gz", compresslevel=9) as tf:
        tf.add(src, arcname=arcname, filter=norm)


def build_assets(cfg: RepoConfig, base: Path) -> Path:
    a = cfg.assets
    a.mkdir(parents=True, exist_ok=True)
    mtime = int(run(["git", "show", "-s", "--format=%ct", "HEAD"], cwd=base).stdout.strip())
    if not (a / "repo.tar.gz").exists():
        _tar_dir(base, "repo", a / "repo.tar.gz", mtime)
    if not (a / "tests_snapshot.tar.gz").exists():
        _tar_dir(base / cfg.test_dir, cfg.test_dir, a / "tests_snapshot.tar.gz", mtime)
    for f in cfg.protected_files:
        shutil.copy2(base / f, a / Path(f).name)
    wheels = a / "wheels"
    if not wheels.exists() or not any(wheels.iterdir()):
        wheels.mkdir(exist_ok=True)
        reqs = cfg.test_requirements + cfg.build_requirements
        run(["pip", "download", "-q", "--only-binary", ":all:", "--no-deps",
             "--python-version", cfg.python_version, "--implementation", "py",
             "-d", str(wheels), *reqs], timeout=600)
    log(f"assets ready in {a.relative_to(cfg.work.parent.parent)}")
    return a


def certify_baseline(cfg: RepoConfig, executor) -> dict:
    """Run the full suite twice at base_commit; every collected test must pass/skip."""
    out = cfg.assets / "baseline.json"
    if out.exists():
        return json.loads(out.read_text())
    results = [executor.run_suite(patch=None, feature_tests={}) for _ in range(2)]
    o1, o2 = results[0]["outcomes"], results[1]["outcomes"]
    if o1 != o2:
        raise RuntimeError("baseline is non-deterministic across two runs")
    failed = [k for k, v in o1.items() if v == "failed"]
    if failed:
        raise RuntimeError(f"baseline has {len(failed)} failing tests, pick another commit: {failed[:5]}")
    passed = sorted(k for k, v in o1.items() if v == "passed")
    data = {
        "repo": cfg.repo_name, "base_ref": cfg.base_ref, "base_commit": cfg.base_commit,
        "executor": executor.name, "passed": passed,
        "skipped": sorted(k for k, v in o1.items() if v == "skipped"),
        "xfailed": sorted(k for k, v in o1.items() if v == "xfailed"),
    }
    out.write_text(json.dumps(data, indent=1))
    log(f"baseline certified: {len(passed)} passed, {len(data['skipped'])} skipped, 0 failed (2/2 identical runs)")
    return data
