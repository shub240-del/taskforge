"""Small shared helpers: logging, subprocess, hashing."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

_T0 = time.time()


def log(msg: str) -> None:
    print(f"[taskforge {time.time() - _T0:7.1f}s] {msg}", file=sys.stderr, flush=True)


def run(cmd, cwd: Path | str | None = None, timeout: int = 300, check: bool = True,
        env: dict | None = None, input: str | None = None) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                       env=env, input=input)
    if check and p.returncode != 0:
        raise RuntimeError(f"command failed ({p.returncode}): {' '.join(map(str, cmd))}\n"
                           f"{p.stdout[-3000:]}\n{p.stderr[-3000:]}")
    return p


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def dump_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
