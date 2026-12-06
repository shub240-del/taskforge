"""Apply model-produced search/replace edits to a pristine checkout and emit a git patch."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


class EditError(Exception):
    pass


def apply_edits(base: Path, edits: list[dict], forbid=("tests/", "pyproject.toml", "CHANGES.md")) -> str:
    """Return a unified git diff (a/ b/ prefixes) for the edits applied on top of base."""
    with tempfile.TemporaryDirectory(prefix="tf-edit-") as td:
        wt = Path(td) / "repo"
        shutil.copytree(base, wt, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        for i, e in enumerate(edits):
            rel = e["path"].lstrip("/")
            if rel.startswith(forbid) or ".." in rel:
                raise EditError(f"edit {i}: path {rel} is not allowed")
            f = wt / rel
            search, replace = e.get("search", ""), e.get("replace", "")
            if search == "":
                if f.exists():
                    raise EditError(f"edit {i}: {rel} exists; empty search only creates new files")
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(replace)
                continue
            if not f.exists():
                raise EditError(f"edit {i}: file {rel} does not exist")
            text = f.read_text()
            n = text.count(search)
            if n != 1:
                # tolerate trailing-whitespace differences once
                s2 = "\n".join(l.rstrip() for l in search.splitlines())
                t2 = "\n".join(l.rstrip() for l in text.splitlines())
                if t2.count(s2) == 1:
                    text, search = t2 + ("\n" if text.endswith("\n") else ""), s2
                else:
                    raise EditError(f"edit {i}: search text occurs {n} times in {rel} (must be exactly 1). "
                                    f"First line of search: {search.splitlines()[0][:120] if search else ''!r}")
            f.write_text(text.replace(search, replace, 1))
        subprocess.run(["git", "add", "-A"], cwd=wt, check=True, capture_output=True)
        diff = subprocess.run(["git", "diff", "--cached", "--no-color", "--no-ext-diff"], cwd=wt,
                              check=True, capture_output=True, text=True).stdout
        if not diff.strip():
            raise EditError("edits produced an empty diff")
        # syntax check every touched python file
        for e in edits:
            p = wt / e["path"].lstrip("/")
            if p.suffix == ".py":
                r = subprocess.run(["python3", "-m", "py_compile", str(p)], capture_output=True, text=True)
                if r.returncode != 0:
                    raise EditError(f"syntax error in {e['path']}: {r.stderr[-800:]}")
        return diff


def touched_files(patch: str) -> list[str]:
    return sorted({l[6:] for l in patch.splitlines() if l.startswith("+++ b/")})
