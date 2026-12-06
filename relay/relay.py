#!/usr/bin/env python3
"""TaskForge LLM relay (stdlib only; runs on any machine with internet access).

Why: the build sandbox has no egress to the Gemini API. The pipeline writes
LLM requests as JSON files into  <queue>/requests/ ; this relay calls Gemini
and writes  <queue>/responses/<id>.json . Every request/response pair is also
recorded in the pipeline's content-addressed cache, so the whole generation is
replayable offline (`taskforge generate --replay`).

Usage:  python relay.py <queue_dir>        (reads GEMINI_API_KEY from env or <queue_dir>/../.env)
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://generativelanguage.googleapis.com/v1beta"


def load_key(queue: Path) -> str:
    key = os.environ.get("GEMINI_API_KEY", "")
    for env in (queue / ".env", queue.parent / ".env"):
        if not key and env.exists():
            for line in env.read_text().splitlines():
                if line.startswith("GEMINI_API_KEY="):
                    key = line.split("=", 1)[1].strip()
    if not key:
        sys.exit("GEMINI_API_KEY not set")
    return key


def http(method: str, url: str, key: str, body: dict | None = None, timeout: int = 420) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def handle(path: Path, queue: Path, key: str) -> None:
    rid = path.stem
    out = queue / "responses" / f"{rid}.json"
    try:
        req = json.loads(path.read_text(encoding="utf-8"))
        if req.get("kind") == "list_models":
            res = http("GET", f"{API}/models?pageSize=200", key)
            result = {"models": [m["name"] for m in res.get("models", [])]}
        else:
            body = {
                "contents": [{"role": "user", "parts": [{"text": req["prompt"]}]}],
                "generationConfig": {"temperature": req.get("temperature", 0.2),
                                     "maxOutputTokens": req.get("max_tokens", 32768)},
            }
            if req.get("system"):
                body["systemInstruction"] = {"parts": [{"text": req["system"]}]}
            if req.get("json"):
                body["generationConfig"]["responseMimeType"] = "application/json"
            models = [req["model"]] + [m for m in req.get("fallback_models", []) if m != req["model"]]
            last, res = None, None
            for model in models:
                for attempt in range(3):
                    try:
                        res = http("POST", f"{API}/models/{model}:generateContent", key, body)
                        req["model"] = model
                        break
                    except urllib.error.HTTPError as e:
                        last = f"HTTP {e.code} ({model}): {e.read().decode()[:600]}"
                        if e.code == 429 and "per day" in last:
                            break  # daily quota gone for this model -> next model
                        if e.code in (429, 500, 502, 503, 504):
                            time.sleep(4 * (attempt + 1))
                            continue
                        raise RuntimeError(last)
                    except (urllib.error.URLError, TimeoutError) as e:
                        last = f"{type(e).__name__} ({model}): {e}"
                        time.sleep(3)
                if res is not None:
                    break
            if res is None:
                raise RuntimeError(last)
            cand = (res.get("candidates") or [{}])[0]
            text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
            result = {"text": text, "usage": res.get("usageMetadata", {}),
                      "finish_reason": cand.get("finishReason"), "model": req["model"]}
        out.write_text(json.dumps(result), encoding="utf-8")
        print(f"[relay] ok   {rid[:12]} {req.get('role', req.get('kind', ''))}", flush=True)
    except Exception as e:  # noqa: BLE001
        out.write_text(json.dumps({"error": f"{type(e).__name__}: {e}"}), encoding="utf-8")
        print(f"[relay] FAIL {rid[:12]} {e}", flush=True)
        traceback.print_exc()
    finally:
        done = queue / "done"
        done.mkdir(exist_ok=True)
        try:
            path.replace(done / path.name)
        except OSError:
            pass


def main() -> None:
    queue = Path(sys.argv[1] if len(sys.argv) > 1 else "queue").resolve()
    for sub in ("requests", "responses", "done"):
        (queue / sub).mkdir(parents=True, exist_ok=True)
    key = load_key(queue)
    print(f"[relay] watching {queue / 'requests'}", flush=True)
    inflight: set[str] = set()
    with ThreadPoolExecutor(max_workers=8) as pool:
        while True:
            for p in sorted((queue / "requests").glob("*.json")):
                if p.name in inflight:
                    continue
                inflight.add(p.name)
                pool.submit(handle, p, queue, key).add_done_callback(
                    lambda _f, n=p.name: inflight.discard(n))
            (queue / "heartbeat.txt").write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
            time.sleep(1.0)


if __name__ == "__main__":
    main()
