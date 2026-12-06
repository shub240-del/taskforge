"""Gate 4: mutation testing of the feature tests.

Mechanical mutants: AST operators applied ONLY to nodes on lines the reference
patch adds (so we measure how well the tests pin down the new behaviour):
  compare-op swap, boolean-op swap, `not` removal, constant tweak, return -> None,
  if-condition negation. Each mutant is spliced into the source by exact node
  offsets (formatting preserved), turned into a patch, and the feature tests run.
Killed = reward < 1.0 (at least one feature test fails).
"""
from __future__ import annotations

import ast
import copy
import difflib
import random
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CMP_SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE,
            ast.LtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def added_lines(patch: str) -> dict[str, set[int]]:
    res: dict[str, set[int]] = {}
    cur, ln = None, 0
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:]
            res.setdefault(cur, set())
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            ln = int(m.group(1)) if m else 0
        elif cur and line.startswith("+") and not line.startswith("+++"):
            res[cur].add(ln)
            ln += 1
        elif cur and not line.startswith("-"):
            ln += 1
    return {k: v for k, v in res.items() if k.endswith(".py") and v}


def _variants(node: ast.AST):
    if isinstance(node, ast.Compare) and type(node.ops[0]) in CMP_SWAP:
        n = copy.deepcopy(node)
        n.ops[0] = CMP_SWAP[type(node.ops[0])]()
        yield "cmp-swap", n
    elif isinstance(node, ast.BoolOp):
        n = copy.deepcopy(node)
        n.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        yield "boolop-swap", n
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        yield "not-removal", copy.deepcopy(node.operand)
    elif isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, bool):
            yield "const-bool", ast.Constant(not v)
        elif isinstance(v, int):
            yield "const-int", ast.Constant(v + 1)
        elif isinstance(v, str) and 0 < len(v) < 200 and not v.strip().startswith(("\n", '"')):
            yield "const-str", ast.Constant(v + "_X" if v else "X")
    elif isinstance(node, ast.Return) and node.value is not None and not (
            isinstance(node.value, ast.Constant) and node.value.value is None):
        yield "return-none", ast.Return(value=ast.Constant(None))


def _splice(src: str, node: ast.AST, new: ast.AST) -> str:
    lines = src.splitlines(keepends=True)
    offs = [0]
    for l in lines:
        offs.append(offs[-1] + len(l.encode()))
    b = src.encode()
    start = offs[node.lineno - 1] + node.col_offset
    end = offs[node.end_lineno - 1] + node.end_col_offset
    rep = ast.unparse(new)
    if isinstance(new, ast.expr) and not isinstance(new, (ast.Constant, ast.Name)):
        rep = f"({rep})"
    return (b[:start] + rep.encode() + b[end:]).decode()


def generate(base: Path, patch: str, limit: int = 24, seed: int = 7) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="tf-mut-") as td:
        wt = Path(td) / "r"
        shutil.copytree(base, wt, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        subprocess.run(["git", "apply", "-"], cwd=wt, input=patch, text=True, check=True, capture_output=True)
        mutants = []
        for rel, lines in added_lines(patch).items():
            orig_base = (base / rel).read_text() if (base / rel).exists() else ""
            solved = (wt / rel).read_text()
            tree = ast.parse(solved)
            for node in ast.walk(tree):
                if not hasattr(node, "lineno") or node.lineno not in lines:
                    continue
                # skip docstrings / pure string statements
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.col_offset <= 8 \
                        and solved.splitlines()[node.lineno - 1].strip().startswith(('"""', "'''")):
                    continue
                for op, new in _variants(node):
                    try:
                        mutated = _splice(solved, node, new)
                        compile(mutated, rel, "exec")
                    except Exception:  # noqa: BLE001
                        continue
                    diff = "".join(difflib.unified_diff(
                        orig_base.splitlines(keepends=True), mutated.splitlines(keepends=True),
                        fromfile=f"a/{rel}" if orig_base else "/dev/null", tofile=f"b/{rel}"))
                    # keep other files of the solution patch intact
                    others = _strip_file(patch, rel)
                    mutants.append({"id": f"{rel}:{node.lineno}:{op}", "op": op, "file": rel,
                                    "line": node.lineno, "patch": others + _git_header(rel, orig_base) + diff})
        random.Random(seed).shuffle(mutants)
        # de-duplicate identical patches
        seen, uniq = set(), []
        for m in mutants:
            if m["patch"] not in seen:
                seen.add(m["patch"])
                uniq.append(m)
        return uniq[:limit]


def _git_header(rel: str, orig: str) -> str:
    return f"diff --git a/{rel} b/{rel}\n" + ("" if orig else "new file mode 100644\n")


def _strip_file(patch: str, rel: str) -> str:
    out, keep = [], True
    for chunk in re.split(r"(?m)^(?=diff --git )", patch):
        if not chunk:
            continue
        if chunk.startswith(f"diff --git a/{rel} b/{rel}"):
            continue
        out.append(chunk)
    return "".join(out)


def run_mutants(ex, draft, mutants: list[dict], workers: int = 6) -> dict:
    def one(m):
        r = ex.run_suite(m["patch"], draft.feature_tests, draft.f2p, [], only_feature=True)
        return m, r
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for m, r in pool.map(one, mutants):
            killed = r["reward"] is None or r["reward"] < 1.0
            results.append({"id": m["id"], "op": m["op"], "reward": r["reward"], "killed": killed,
                            "apply_error": r.get("apply_error", "")[:300]})
    valid = [x for x in results if not x["apply_error"]]
    killed = sum(x["killed"] for x in valid)
    return {"total": len(valid), "killed": killed,
            "kill_rate": round(killed / len(valid), 3) if valid else None,
            "survivors": [x for x in valid if not x["killed"]], "results": results}
