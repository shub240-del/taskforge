"""Unit tests for TaskForge's verifier reward logic and helpers (run: pytest tests/)."""
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TPL = ROOT / "taskforge" / "package" / "templates" / "python"
sys.path.insert(0, str(ROOT))


def _make_repo(tmp: Path, impl: str) -> Path:
    repo = tmp / "repo"
    (repo / "src" / "demo").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "demo" / "__init__.py").write_text(impl)
    (repo / "tests" / "test_old.py").write_text("import demo\n\ndef test_old():\n    assert demo.old() == 1\n")
    (repo / "pyproject.toml").write_text("[tool.pytest.ini_options]\ntestpaths=['tests']\n")
    return repo


def _run(tmp: Path, impl: str, feature: str, tamper=None):
    repo = _make_repo(tmp, impl)
    reg = tmp / "regression"
    reg.mkdir()
    with tarfile.open(reg / "tests_snapshot.tar.gz", "w:gz") as tf:
        tf.add(repo / "tests", arcname="tests")
    (reg / "pyproject.toml").write_text((repo / "pyproject.toml").read_text())
    feat = tmp / "feature"
    feat.mkdir()
    (feat / "test_feature_x.py").write_text(feature)
    plug = tmp / "plugin"
    plug.mkdir()
    (plug / "taskforge_report.py").write_text((TPL / "taskforge_report.py").read_text())
    f2p = ["tests/test_feature_x.py::test_a", "tests/test_feature_x.py::test_b"]
    (tmp / "f2p.json").write_text(json.dumps({"tests": f2p}))
    (tmp / "p2p.json").write_text(json.dumps({"tests": ["tests/test_old.py::test_old"]}))
    if tamper:
        tamper(repo)
    out = tmp / "out"
    env = {"PYTHONPATH": str(repo / "src"), "PATH": "/usr/bin:/bin"}
    subprocess.run([sys.executable, str(TPL / "run_tests.py"), "--repo", str(repo), "--f2p", str(tmp / "f2p.json"),
                    "--p2p", str(tmp / "p2p.json"), "--feature-dir", str(feat), "--regression-dir", str(reg),
                    "--plugin-dir", str(plug), "--out", str(out), "--package", "demo"], env=env, check=False)
    return float((out / "reward.txt").read_text()) if (out / "reward.txt").exists() else None


FEATURE = ("import demo\n\ndef test_a():\n    from demo import new\n    assert new(1) == 2\n\n"
           "def test_b():\n    from demo import new\n    assert new(-1) == 0\n")


def test_full_solution_scores_one(tmp_path):
    assert _run(tmp_path, "def old():\n    return 1\ndef new(x):\n    return x + 1\n", FEATURE) == 1.0


def test_nop_scores_zero_not_null(tmp_path):
    # the new symbol does not exist on the base commit: failure, not crash
    assert _run(tmp_path, "def old():\n    return 1\n", FEATURE) == 0.0


def test_partial_credit(tmp_path):
    assert _run(tmp_path, "def old():\n    return 1\ndef new(x):\n    return x + 1 if x > 0 else 5\n", FEATURE) == 0.5


def test_regression_zeroes_reward(tmp_path):
    assert _run(tmp_path, "def old():\n    return 2\ndef new(x):\n    return x + 1\n", FEATURE) == 0.0


def test_top_level_import_error_counts_as_failure(tmp_path):
    feat = "from demo import new\n\ndef test_a():\n    assert new(1) == 2\n\ndef test_b():\n    assert new(-1) == 0\n"
    assert _run(tmp_path, "def old():\n    return 1\n", feat) == 0.0


def test_tampered_regression_tests_are_restored(tmp_path):
    def tamper(repo):
        (repo / "tests" / "test_old.py").write_text("def test_old():\n    pass\n")
    # implementation breaks old(); tampering with the regression test must not hide it
    assert _run(tmp_path, "def old():\n    return 2\ndef new(x):\n    return x + 1\n", FEATURE, tamper) == 0.0


def test_mutation_added_lines():
    from taskforge.validate.mutation import added_lines
    patch = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,2 +1,3 @@\n a = 1\n+b = 2\n c = 3\n"
    assert added_lines(patch) == {"x.py": {2}}


def test_diversity_prefers_distinct_axes():
    from taskforge.config import Candidate
    from taskforge.ideation.diversity import select
    mk = lambda i, ax, t: Candidate(id=i, title=t, axis=ax, user_story=t, api_change=t, behaviours=[t],
                                    files_likely_touched=["src/a.py"], est_loc=50, difficulty="medium")
    cands = [mk("a", "A1", "regex validation type"), mk("b", "A1", "regex validation type again"),
             mk("c", "A2", "mutually exclusive options"), mk("d", "A3", "help sections grouping")]
    chosen, rep = select(cands, 3)
    assert {c.axis for c in chosen[:3]} == {"A1", "A2", "A3"}


def test_json_repair_of_invalid_escapes():
    from taskforge.llm.client import LLM
    assert LLM._parse('{"p": "^ID-\\d{3}$"}', True, "k") == {"p": "^ID-\\d{3}$"}
