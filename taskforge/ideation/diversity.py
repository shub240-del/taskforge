"""Diversity engine: pick N candidates that differ in behaviour, not wording.

Similarity = max(TF-IDF cosine of the behavioural description, Jaccard of the
files the feature is expected to touch). Greedy max-min selection with hard
constraints: distinct axes first, pairwise similarity < threshold, mixed difficulty.
Pure Python (no embedding service needed -> reproducible offline).
"""
from __future__ import annotations

import math
import re
from collections import Counter

from ..config import Candidate

STOP = set("a an the of to and or in on for with is are be by as that this it its from at when if "
           "not no must should can will into than then so any all each new existing option options "
           "command commands click user users".split())


def _tokens(c: Candidate) -> list[str]:
    text = " ".join([c.title, c.user_story, c.api_change, " ".join(c.behaviours)]).lower()
    return [w for w in re.findall(r"[a-z_][a-z0-9_]+", text) if w not in STOP and len(w) > 2]


def similarity_matrix(cands: list[Candidate]) -> list[list[float]]:
    docs = [Counter(_tokens(c)) for c in cands]
    df = Counter(w for d in docs for w in d)
    n = len(docs)
    vecs = []
    for d in docs:
        v = {w: (1 + math.log(tf)) * math.log((n + 1) / (df[w] + 0.5)) for w, tf in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs.append({w: x / norm for w, x in v.items()})
    m = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                m[i][j] = 1.0
                continue
            cos = sum(vecs[i][w] * vecs[j].get(w, 0.0) for w in vecs[i])
            fi, fj = set(cands[i].files_likely_touched), set(cands[j].files_likely_touched)
            jac = len(fi & fj) / len(fi | fj) if fi | fj else 0.0
            m[i][j] = round(max(cos, 0.6 * jac), 3)
    return m


def select(cands: list[Candidate], k: int, threshold: float = 0.5) -> tuple[list[Candidate], dict]:
    m = similarity_matrix(cands)
    order = sorted(range(len(cands)), key=lambda i: ({"medium": 0, "hard": 1, "easy": 2}.get(cands[i].difficulty, 3), i))
    chosen: list[int] = []
    # pass 1: one per axis, respecting threshold
    for i in order:
        if len(chosen) >= k:
            break
        if cands[i].axis in {cands[j].axis for j in chosen}:
            continue
        if all(m[i][j] < threshold for j in chosen):
            chosen.append(i)
    # pass 2: fill remaining slots with the most dissimilar remaining candidates
    while len(chosen) < k and len(chosen) < len(cands):
        rest = [i for i in range(len(cands)) if i not in chosen]
        best = min(rest, key=lambda i: max((m[i][j] for j in chosen), default=0))
        chosen.append(best)
    report = {"ids": [c.id for c in cands], "matrix": m, "chosen": [cands[i].id for i in chosen],
              "threshold": threshold,
              "max_pairwise_chosen": max((m[a][b] for a in chosen for b in chosen if a != b), default=0)}
    backups = [cands[i] for i in range(len(cands)) if i not in chosen]
    report["backups"] = [c.id for c in backups]
    return [cands[i] for i in chosen] + backups, report
