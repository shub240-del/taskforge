"""Stage 8: render a Harbor v0.25 task package (byte-stable, no timestamps)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..config import ROOT, VERSION, RepoConfig, TaskDraft

TEMPLATES = ROOT / "taskforge" / "package" / "templates"


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def _toml_list(xs) -> str:
    return "[" + ", ".join(_toml_str(str(x)) for x in xs) + "]"


def dockerfile(cfg: RepoConfig) -> str:
    return f"""# TaskForge environment for {cfg.repo_name} @ {cfg.base_ref}
# Hermetic build: the repository snapshot (exactly base_commit, .git included,
# no remote) and pinned wheels ship in this build context, so the image builds
# identically offline and the agent cannot fetch future upstream history.
FROM {cfg.base_image}
ARG BASE_COMMIT={cfg.base_commit}
ENV PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
COPY repo.tar.gz /tmp/repo.tar.gz
COPY wheels/ /tmp/wheels/
RUN mkdir -p /app \\
 && tar -xzf /tmp/repo.tar.gz -C /app \\
 && git config --global --add safe.directory /app/repo \\
 && test "$(git -C /app/repo rev-parse HEAD)" = "$BASE_COMMIT" \\
 && pip install --no-cache-dir --find-links /tmp/wheels {' '.join(cfg.build_requirements)} {' '.join(cfg.test_requirements)} \\
 && pip install --no-cache-dir --no-deps --no-build-isolation -e /app/repo \\
 && rm -rf /tmp/wheels /tmp/repo.tar.gz \\
 && git config --global user.email "agent@taskforge.local" \\
 && git config --global user.name "agent"
WORKDIR /app/repo
"""


TEST_SH = """#!/bin/bash
# TaskForge verifier entrypoint (Harbor uploads tests/ to /tests).
# Reward: any pass_to_pass failure -> 0.0; else fraction of fail_to_pass passing.
# Exits non-zero WITHOUT a reward file only on an environment crash (null reward).
set -uo pipefail
mkdir -p /logs/verifier
cd /app/repo || exit 2
python3 /tests/run_tests.py \\
  --repo /app/repo \\
  --f2p /tests/fail_to_pass.json \\
  --p2p /tests/pass_to_pass.json \\
  --feature-dir /tests/feature \\
  --regression-dir /tests/regression \\
  --plugin-dir /tests/plugin \\
  --out /logs/verifier \\
  --package {package}
"""

SOLVE_SH = """#!/bin/bash
# Oracle: apply the reference implementation (Harbor copies solution/ to /solution).
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn /solution/solution.patch
"""


def task_toml(cfg: RepoConfig, d: TaskDraft) -> str:
    c, m = d.candidate, d.metrics
    name = f"{cfg.org}/{d.task_id}"
    return f"""schema_version = "1.4"
source = "taskforge"

[task]
name = {_toml_str(name)}
description = {_toml_str(c.title)}
keywords = {_toml_list([cfg.language, cfg.key, "feature", c.axis, c.difficulty])}
authors = [{{ name = "TaskForge pipeline" }}]

[metadata]
repo_url = {_toml_str(cfg.repo_url.removesuffix('.git'))}
repo_name = {_toml_str(cfg.repo_name)}
base_ref = {_toml_str(cfg.base_ref)}
base_commit = {_toml_str(cfg.base_commit)}
language = {_toml_str(cfg.language)}
test_runner = {_toml_str(cfg.test_runner)}
license = {_toml_str(cfg.license)}
task_license = {_toml_str(cfg.license)}
license_note = "Repository code is redistributed under its upstream license; generated task content is released under the same license."
task_type = "feature"
category = "programming"
variation_axis = {_toml_str(c.axis)}
difficulty = {_toml_str(c.difficulty)}
difficulty_explanation = {_toml_str(m.get('difficulty_explanation', c.rationale))}
files_touched_by_reference = {_toml_list(m.get('files_touched', []))}
requirement_count = {len(d.requirement_ids)}
fail_to_pass_count = {len(d.f2p)}
pass_to_pass_count = {len(d.p2p)}
mutation_kill_rate = {m.get('mutation_kill_rate', 0.0)}
redteam_detected = {_toml_str(m.get('redteam_detected', 'n/a'))}
generator = {_toml_str('taskforge ' + VERSION)}
generator_models = {_toml_list(m.get('models', []))}

[environment]
build_timeout_sec = 1200
cpus = 2
memory_mb = 4096
storage_mb = 10240
workdir = "/app/repo"

[agent]
timeout_sec = 1800

[verifier]
timeout_sec = 900
environment_mode = "shared"

[solution]
env = {{}}
"""


def write_package(cfg: RepoConfig, d: TaskDraft, out_root: Path) -> Path:
    tdir = out_root / d.task_id
    if tdir.exists():
        shutil.rmtree(tdir)
    (tdir / "environment").mkdir(parents=True)
    (tdir / "solution").mkdir()
    tests = tdir / "tests"
    for sub in ("feature", "regression", "plugin"):
        (tests / sub).mkdir(parents=True)

    (tdir / "instruction.md").write_text(d.instruction.rstrip() + "\n")
    (tdir / "task.toml").write_text(task_toml(cfg, d))

    env = tdir / "environment"
    (env / "Dockerfile").write_text(dockerfile(cfg))
    shutil.copy2(cfg.assets / "repo.tar.gz", env / "repo.tar.gz")
    shutil.copytree(cfg.assets / "wheels", env / "wheels")

    (tdir / "solution" / "solution.patch").write_text(d.solution_patch)
    (tdir / "solution" / "solve.sh").write_text(SOLVE_SH)

    tpl = TEMPLATES / cfg.language
    (tests / "test.sh").write_text(TEST_SH.format(package=cfg.package))
    shutil.copy2(tpl / "run_tests.py", tests / "run_tests.py")
    shutil.copy2(tpl / "taskforge_report.py", tests / "plugin" / "taskforge_report.py")
    shutil.copy2(cfg.assets / "tests_snapshot.tar.gz", tests / "regression" / "tests_snapshot.tar.gz")
    for f in cfg.protected_files:
        shutil.copy2(cfg.assets / Path(f).name, tests / "regression" / Path(f).name)
    for name, src in sorted(d.feature_tests.items()):
        (tests / "feature" / name).write_text(src)
    (tests / "fail_to_pass.json").write_text(json.dumps(
        {"runner": cfg.test_runner, "count": len(d.f2p), "tests": d.f2p}, indent=2) + "\n")
    (tests / "pass_to_pass.json").write_text(json.dumps(
        {"runner": cfg.test_runner, "count": len(d.p2p), "tests": d.p2p}, indent=1) + "\n")
    for sh in (tests / "test.sh", tdir / "solution" / "solve.sh"):
        sh.chmod(0o755)
    return tdir
