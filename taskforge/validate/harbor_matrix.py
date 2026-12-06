"""Gate 3: run the exact Harbor validation matrix from the challenge brief.

  harbor run -p <task_dir> -a nop    -k 1 -o <out_dir> --no-delete -y   -> expect 0.0
  harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y   -> expect 1.0
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

from ..config import ROOT, RepoConfig
from ..util import dump_json, log

EXPECTED = {"nop": 0.0, "oracle": 1.0}


def _reward(out: Path) -> tuple[float | None, dict]:
    rewards = sorted(out.rglob("verifier/reward.txt"))
    details = sorted(out.rglob("verifier/details.json"))
    r = float(rewards[-1].read_text()) if rewards else None
    d = json.loads(details[-1].read_text()) if details else {}
    return r, d


def run_one(task_dir: Path, agent: str, out_root: Path) -> dict:
    out = out_root / task_dir.name / agent
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    cmd = ["harbor", "run", "-p", str(task_dir), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    (out / "harbor_stdout.txt").write_text(p.stdout[-20000:] + "\n--- stderr ---\n" + p.stderr[-20000:])
    r, d = _reward(out)
    ok = r is not None and abs(r - EXPECTED[agent]) < 1e-9
    log(f"harbor {agent:6s} {task_dir.name}: reward={r} expected={EXPECTED[agent]} {'OK' if ok else 'MISMATCH'}")
    return {"task": task_dir.name, "agent": agent, "command": " ".join(cmd), "reward": r,
            "expected": EXPECTED[agent], "ok": ok, "seconds": round(time.time() - t0, 1),
            "f2p": f"{d.get('f2p_passed')}/{d.get('f2p_total')}", "p2p_failed": d.get("p2p_failed")}


def run_matrix(cfg: RepoConfig, task: str | None, agents: list[str]) -> dict:
    tasks_root = ROOT / "tasks" / cfg.key
    out_root = ROOT / "runs" / cfg.key / "harbor"
    dirs = [tasks_root / task] if task else sorted(p for p in tasks_root.iterdir() if (p / "task.toml").exists())
    res = {}
    for td in dirs:
        for a in agents:
            res[f"{td.name}:{a}"] = run_one(td, a, out_root)
    prev = out_root / "matrix.json"
    allres = json.loads(prev.read_text()) if prev.exists() else {}
    allres.update(res)
    dump_json(prev, allres)
    return res
