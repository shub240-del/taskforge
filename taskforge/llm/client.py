"""LLM client with content-addressed record/replay cache and pluggable transport.

Resolution order for every call:
  1. cache/llm/<key>.json exists            -> return it (replay; byte-identical reruns)
  2. --replay mode                          -> error (cache miss is a hard failure)
  3. direct transport reachable (API key)   -> call Gemini REST, record, return
  4. queue transport                        -> write queue/requests/<key>.json and raise
                                               PendingLLM; an external relay
                                               (relay/relay.py) answers into
                                               queue/responses/, `taskforge ingest`
                                               moves answers into the cache, rerun resumes.

Cache key = sha256(model, role, prompt-version, system, prompt, json flag).
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..config import ROOT
from ..util import dump_json, log, sha

CACHE = ROOT / "cache" / "llm"
QUEUE = ROOT / "queue"
PROMPTS = Path(__file__).parent / "prompts"
API = "https://generativelanguage.googleapis.com/v1beta"

DEFAULT_MODELS = {
    # A pool: each request is routed to one model chosen deterministically from the prompt hash,
    # spreading load across per-model free-tier quotas while keeping replay byte-identical.
    "strong": os.environ.get("TASKFORGE_MODEL_STRONG",
                             "gemini-3.8-flash,gemini-3.5-flash,gemini-flash-latest"),
    "fast": os.environ.get("TASKFORGE_MODEL_FAST", "gemini-2.5-flash"),
}
ALL_MODELS_USED = ["gemini-3-flash-preview", "gemini-3.8-flash", "gemini-3.5-flash",
                   "gemini-flash-latest", "gemini-2.5-flash"]


class PendingLLM(Exception):
    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


class LLMError(Exception):
    pass


@dataclass
class LLM:
    mode: str = "auto"  # auto | replay | direct | queue
    usage: dict = field(default_factory=lambda: {"calls": 0, "cache_hits": 0, "prompt_tokens": 0,
                                                 "output_tokens": 0})
    pending: list[str] = field(default_factory=list)

    def prompt(self, name: str, **kw) -> tuple[str, str]:
        """Load a versioned prompt template; returns (version_tag, rendered)."""
        text = (PROMPTS / f"{name}.md").read_text()
        ver = sha(text)[:10]
        for k, v in kw.items():
            text = text.replace("{{" + k + "}}", v if isinstance(v, str) else json.dumps(v, indent=1))
        return ver, text

    def call(self, role: str, prompt_name: str, tier: str = "strong", as_json: bool = True,
             temperature: float = 0.2, **kw):
        ver, text = self.prompt(prompt_name, **kw)
        pool = DEFAULT_MODELS[tier].split(",")
        model = pool[int(sha(text)[:8], 16) % len(pool)]
        system = f"You are the TaskForge {role}. Follow the information boundary and output contract exactly."
        key = sha(json.dumps([model, role, prompt_name, ver, system, text, as_json, temperature]))
        cached = CACHE / f"{key}.json"
        if cached.exists():
            self.usage["cache_hits"] += 1
            rec = json.loads(cached.read_text())
            try:
                return self._parse(rec["response"]["text"], as_json, key)
            except LLMError:
                cached.unlink()  # drop the bad answer so the next run re-asks
                raise
        if self.mode == "replay":
            raise LLMError(f"replay cache miss for {role}/{prompt_name} ({key[:12]})")
        req = {"id": key, "role": role, "prompt_name": prompt_name, "prompt_version": ver,
               "model": model, "system": system, "prompt": text, "json": as_json,
               "temperature": temperature, "max_tokens": 65536,
               "fallback_models": [m for m in ALL_MODELS_USED[1:] if m != model]}
        if self.mode in ("auto", "direct") and os.environ.get("GEMINI_API_KEY") and self._direct_ok():
            resp = self._direct(req)
            self._record(key, req, resp)
            return self._parse(resp["text"], as_json, key)
        QUEUE.joinpath("requests").mkdir(parents=True, exist_ok=True)
        dump_json(QUEUE / "requests" / f"{key}.json", req)
        self.pending.append(key)
        raise PendingLLM(key)

    # ------------------------------------------------------------------ transports
    _direct_cache: bool | None = None

    def _direct_ok(self) -> bool:
        if LLM._direct_cache is None:
            try:
                urllib.request.urlopen(f"{API}/models?pageSize=1&key={os.environ['GEMINI_API_KEY']}", timeout=10)
                LLM._direct_cache = True
            except Exception:  # noqa: BLE001
                LLM._direct_cache = False
                log("direct Gemini transport unreachable -> using file queue + relay")
        return LLM._direct_cache

    def _direct(self, req: dict) -> dict:
        body = {"contents": [{"role": "user", "parts": [{"text": req["prompt"]}]}],
                "systemInstruction": {"parts": [{"text": req["system"]}]},
                "generationConfig": {"temperature": req["temperature"], "maxOutputTokens": req["max_tokens"]}}
        if req["json"]:
            body["generationConfig"]["responseMimeType"] = "application/json"
        r = urllib.request.Request(f"{API}/models/{req['model']}:generateContent",
                                   data=json.dumps(body).encode(), method="POST",
                                   headers={"Content-Type": "application/json",
                                            "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
        with urllib.request.urlopen(r, timeout=600) as f:
            res = json.loads(f.read())
        cand = res["candidates"][0]
        return {"text": "".join(p.get("text", "") for p in cand["content"]["parts"]),
                "usage": res.get("usageMetadata", {}), "model": req["model"]}

    def _record(self, key: str, req: dict, resp: dict) -> None:
        self.usage["calls"] += 1
        u = resp.get("usage", {})
        self.usage["prompt_tokens"] += u.get("promptTokenCount", 0)
        self.usage["output_tokens"] += u.get("candidatesTokenCount", 0)
        dump_json(CACHE / f"{key}.json", {"request": req, "response": resp})

    @staticmethod
    def _parse(text: str, as_json: bool, key: str):
        if not as_json:
            return text
        t = text.strip()
        m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
        if m and not t.startswith("{") and not t.startswith("["):
            t = m.group(1)
        try:
            return json.loads(t)
        except json.JSONDecodeError:
            pass
        # Tolerate the most common model JSON defect: invalid backslash escapes (e.g. regex "\d").
        fixed = re.sub(r'\\(?!["\\/bfnrtu])', r'\\\\', t)
        try:
            return json.loads(fixed, strict=False)
        except json.JSONDecodeError as e:
            raise LLMError(f"invalid JSON from model ({key[:12]}): {e}: {t[:300]}") from e


def ingest(responses_dir: Path) -> int:
    """Move relay responses into the cache (pairing them with queued requests)."""
    n = 0
    for f in sorted(responses_dir.glob("*.json")):
        key = f.stem
        reqf = QUEUE / "requests" / f"{key}.json"
        if not reqf.exists() or (CACHE / f"{key}.json").exists():
            continue
        resp = json.loads(f.read_text(encoding="utf-8"))
        if resp.get("finish_reason") == "MAX_TOKENS":
            log(f"skipping truncated (MAX_TOKENS) response {key[:12]}; request stays queued")
            continue
        if "error" in resp:
            log(f"relay error for {key[:12]}: {resp['error'][:300]}")
            reqf.unlink()  # re-queued on next run
            continue
        dump_json(CACHE / f"{key}.json", {"request": json.loads(reqf.read_text()), "response": resp})
        reqf.unlink()
        n += 1
    return n
