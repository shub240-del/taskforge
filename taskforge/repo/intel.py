"""Stage 2: Repo Intelligence — a compact, grounded map of the codebase.

Static (AST) extraction of public classes/functions with signatures and the
first docstring line, the public export list, the test-file <-> module map and
a digest of the most recent changelog entries. This is the grounding context
for ideation, so ideas target real extension points instead of hallucinations.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from ..config import RepoConfig


def _sig(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    try:
        args = ast.unparse(fn.args)
    except Exception:  # noqa: BLE001
        args = "..."
    ret = f" -> {ast.unparse(fn.returns)}" if fn.returns is not None else ""
    return f"{fn.name}({args}){ret}"


def _doc1(node) -> str:
    d = ast.get_docstring(node) or ""
    return d.strip().splitlines()[0][:140] if d.strip() else ""


def module_outline(path: Path, include_private: bool = False) -> list[str]:
    tree = ast.parse(path.read_text())
    out: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if include_private or not node.name.startswith("_"):
                out.append(f"def {_sig(node)}  # {_doc1(node)}")
        elif isinstance(node, ast.ClassDef):
            if not include_private and node.name.startswith("_"):
                continue
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            out.append(f"class {node.name}({bases})  # {_doc1(node)}")
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                        not sub.name.startswith("_") or sub.name == "__init__"):
                    out.append(f"    def {_sig(sub)}")
    return out


def build_intel(cfg: RepoConfig) -> dict:
    base = cfg.work / "base"
    src = base / cfg.src_dirs[0]
    modules = {}
    for f in sorted(src.glob("*.py")):
        rel = str(f.relative_to(base))
        modules[rel] = {"lines": len(f.read_text().splitlines()), "outline": module_outline(f)}
    init = (src / "__init__.py").read_text()
    exports = sorted(set(re.findall(r"from \.\w+ import (\w+) as \1", init)))
    tests = {}
    for t in sorted((base / cfg.test_dir).rglob("test_*.py")):
        txt = t.read_text()
        mods = sorted(set(re.findall(r"(?:from|import) click\.(\w+)", txt)))
        tests[str(t.relative_to(base))] = {"tests": txt.count("\ndef test_"), "imports": mods}
    changes = (base / "CHANGES.md").read_text()
    recent = "\n".join(changes.split("\n## ")[0:4])[:9000]
    intel = {"repo": cfg.repo_name, "base_ref": cfg.base_ref, "base_commit": cfg.base_commit,
             "exports": exports, "modules": modules, "tests": tests, "recent_changes": recent}
    out = cfg.work / "intel.json"
    out.write_text(json.dumps(intel, indent=1))
    return intel


def intel_digest(intel: dict, max_chars: int = 60000) -> str:
    parts = [f"# Repository: {intel['repo']} @ {intel['base_ref']} ({intel['base_commit']})",
             "## Public exports of the package", ", ".join(intel["exports"]), "## Module outlines"]
    for mod, info in intel["modules"].items():
        parts.append(f"### {mod} ({info['lines']} lines)")
        parts.extend(info["outline"])
    parts.append("## Test files (test count, click modules imported)")
    parts.extend(f"- {k}: {v['tests']} tests, imports {v['imports']}" for k, v in intel["tests"].items())
    parts.append("## Most recent changelog entries (features already shipped — do NOT propose these)")
    parts.append(intel["recent_changes"])
    text = "\n".join(parts)
    return text[:max_chars]
