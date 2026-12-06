"""Upstream novelty guard: reject features that already exist (at base) or that
upstream added later. Runs against a SEPARATE full clone — never the task image."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from ..config import Candidate, RepoConfig
from ..util import run


def full_clone(cfg: RepoConfig) -> Path:
    d = cfg.work / "upstream"
    if not (d / ".git").exists():
        run(["git", "clone", "-q", "--filter=blob:none", cfg.repo_url, str(d)], timeout=900)
    else:
        run(["git", "fetch", "-q", "origin"], cwd=d, timeout=600, check=False)
    return d


def check(cfg: RepoConfig, c: Candidate) -> dict:
    up = full_clone(cfg)
    base = cfg.work / "base"
    hits, existing, new = [], [], []
    kws = [k for k in c.novelty_keywords if len(k) >= 4 and re.search(r"[A-Za-z]", k)][:8]
    for kw in kws:
        g = subprocess.run(["git", "grep", "-n", "-F", kw, "--", "src"], cwd=base,
                           capture_output=True, text=True)
        (existing if g.stdout.strip() else new).append(kw)
    # Identifiers that already exist at base (e.g. `IntRange`) say nothing about whether the
    # *feature* exists. The new identifiers a feature introduces are the signal: if any of them
    # already appears upstream (later commits on main), the feature was shipped -> reject.
    for kw in new:
        g2 = subprocess.run(["git", "grep", "-n", "-F", kw, "origin/HEAD", "--", "src", "docs", "CHANGES.md"],
                            cwd=up, capture_output=True, text=True)
        if g2.stdout.strip():
            hits.append({"keyword": kw, "where": "upstream_main", "evidence": g2.stdout.splitlines()[:3]})
    verdict = "novel" if new and not hits else ("duplicate" if hits else "unverifiable")
    return {"candidate": c.id, "new_identifiers": new, "existing_identifiers": existing,
            "hits": hits, "verdict": verdict, "novel": verdict != "duplicate"}
