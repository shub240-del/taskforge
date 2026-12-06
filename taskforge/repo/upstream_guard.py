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
    hits = []
    kws = [k for k in c.novelty_keywords if len(k) >= 5 and re.search(r"[A-Za-z]", k)][:6]
    for kw in kws:
        # present already at the base commit?
        g = subprocess.run(["git", "grep", "-n", "-F", kw, "--", "src", "docs", "CHANGES.md"], cwd=base,
                           capture_output=True, text=True)
        if g.stdout.strip():
            hits.append({"keyword": kw, "where": "base_commit", "evidence": g.stdout.splitlines()[:3]})
            continue
        # added upstream after the base commit (any branch head / main)?
        g2 = subprocess.run(["git", "grep", "-n", "-F", kw, "origin/HEAD", "--", "src", "docs", "CHANGES.md"],
                            cwd=up, capture_output=True, text=True)
        if g2.stdout.strip():
            hits.append({"keyword": kw, "where": "upstream_main", "evidence": g2.stdout.splitlines()[:3]})
    return {"candidate": c.id, "keywords_checked": kws, "hits": hits, "novel": not hits}
