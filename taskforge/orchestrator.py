"""Resumable generate -> adversarially verify -> certify pipeline.

Each candidate advances through a per-draft state machine:
  spec -> impl (+regression repair) -> blind tests -> gate1 (F2P/P2P, repair loop)
  -> gate2 flake -> gate4 mutation (+hardening) -> red team (+hardening) -> audit
  -> certified
Any LLM cache miss raises PendingLLM; the draft parks, others continue, and the
run exits with code 75 so a relay can answer. Re-running resumes exactly where it
stopped (state in runs/<repo>/state.json; all LLM answers in cache/llm/).
"""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path

import yaml

from .authoring.edits import EditError, apply_edits, touched_files
from .config import ROOT, Candidate, RepoConfig, TaskDraft
from .ideation.diversity import select
from .llm.client import LLM, LLMError, PendingLLM
from .repo import upstream_guard
from .repo.intel import build_intel, intel_digest
from .util import dump_json, log
from .validate import mutation
from .validate.matrix import gate1, gate2, reward_of

MAX_IMPL_ROUNDS = 3
MAX_TEST_ROUNDS = 4


class Orchestrator:
    def __init__(self, cfg: RepoConfig, ex, llm: LLM, n: int | None = None, parallel_drafts: int = 7):
        self.cfg, self.ex, self.llm = cfg, ex, llm
        self.n = n or cfg.n_tasks
        self.parallel = parallel_drafts
        self.run_dir = ROOT / "runs" / cfg.key
        self.state_path = self.run_dir / "state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {"drafts": {}}
        self.baseline = json.loads((cfg.assets / "baseline.json").read_text())

    # ----------------------------------------------------------------- helpers
    def save(self) -> None:
        dump_json(self.state_path, self.state)

    def source_for(self, files: list[str]) -> str:
        base = self.cfg.work / "base"
        out = []
        for f in sorted(set(files)):
            p = base / f
            if p.exists() and p.suffix == ".py":
                out.append(f"===== FILE: {f} =====\n{p.read_text()}")
        # always include the package __init__ so exports are visible
        init = f"{self.cfg.src_dirs[0]}/__init__.py"
        if init not in files:
            out.append(f"===== FILE: {init} =====\n{(base / init).read_text()}")
        return "\n\n".join(out)

    # ----------------------------------------------------------------- ideation
    def ideate(self) -> list[Candidate]:
        if "selection" in self.state:
            return [Candidate(**c) for c in self.state["candidates"]]
        intel = build_intel(self.cfg)
        tax = yaml.safe_load((ROOT / "configs" / "taxonomy.yaml").read_text())[self.cfg.key]
        res = self.llm.call("Architect", "ideate", tier="strong", temperature=0.7,
                            taxonomy="\n".join(f"- {k}: {v}" for k, v in tax.items()),
                            n=str(self.cfg.n_candidates), intel=intel_digest(intel))
        cands = []
        for raw in res["candidates"]:
            try:
                c = Candidate(**raw)
            except Exception:  # noqa: BLE001
                continue
            c.files_likely_touched = [f for f in c.files_likely_touched if f.startswith("src/")] or ["src/click/core.py"]
            cands.append(c)
        novelty = [upstream_guard.check(self.cfg, c) for c in cands]
        dump_json(self.run_dir / "novelty.json", novelty)
        # prefer candidates whose novelty is positively verified; keep unverifiable ones as backups
        novel = [c for c, nv in zip(cands, novelty) if nv["verdict"] == "novel"] + \
                [c for c, nv in zip(cands, novelty) if nv["verdict"] == "unverifiable"]
        log(f"ideation: {len(cands)} candidates, {len(novel)} novel after upstream guard")
        ordered, div = select(novel, self.n)
        dump_json(self.run_dir / "diversity.json", div)
        self.state["candidates"] = [c.model_dump() for c in ordered]
        self.state["selection"] = div
        self.state["rejected_upstream"] = [nv for nv in novelty if not nv["novel"]]
        self.save()
        return ordered

    # ----------------------------------------------------------------- per-draft steps
    def step(self, d: TaskDraft, st: dict) -> None:
        c = d.candidate
        if "spec" not in st:
            src = self.source_for(c.files_likely_touched)
            r = self.llm.call("Architect", "spec", tier="strong", candidate=c.model_dump(), source=src)
            st["spec"] = {"instruction": r["instruction"], "requirement_ids": r["requirement_ids"],
                          "files_touched": [f for f in r.get("files_touched", []) if f.startswith("src/")],
                          "difficulty_explanation": r.get("difficulty_explanation", "")}
            self.save()
        d.instruction = st["spec"]["instruction"]
        d.requirement_ids = st["spec"]["requirement_ids"]
        files = sorted(set(c.files_likely_touched + st["spec"]["files_touched"]))
        src = self.source_for(files)

        # --- reference implementation, repaired until the existing suite stays green
        while "patch" not in st:
            rnd = st.setdefault("impl_round", 0)
            if rnd >= MAX_IMPL_ROUNDS:
                raise RuntimeError("implementation failed after max rounds")
            fb = st.get("impl_feedback", "")
            r = self.llm.call("Implementer", "implement", tier="strong", instruction=d.instruction,
                              source=src, feedback=(f"PREVIOUS ATTEMPT FAILED — fix this:\n{fb}" if fb else ""))
            try:
                patch = apply_edits(self.cfg.work / "base", r["edits"])
            except (EditError, KeyError, TypeError) as e:
                st["impl_feedback"] = f"Your edits could not be applied: {e}"
                st["impl_round"] = rnd + 1
                d.history.append({"step": "impl", "round": rnd, "error": str(e)[:500]})
                self.save()
                continue
            res = self.ex.run_suite(patch, {}, [], self.baseline["passed"])
            bad = res.get("details", {}).get("p2p_failed_ids", []) if res["reward"] is not None else ["<crash>"]
            if bad:
                st["impl_feedback"] = (f"Your change broke existing tests: {bad[:15]}\n"
                                       f"Log tail:\n{res.get('log_tail', res.get('apply_error', ''))[:5000]}")
                st["impl_round"] = rnd + 1
                d.history.append({"step": "impl", "round": rnd, "regressions": bad[:15]})
                self.save()
                continue
            st["patch"] = patch
            self.save()
        d.solution_patch = st["patch"]

        # --- blind tests + Gate 1 repair loop
        while "gate1" not in st:
            rnd = st.setdefault("test_round", 0)
            if rnd >= MAX_TEST_ROUNDS:
                raise RuntimeError("tests could not be aligned with spec+solution")
            fb = st.get("test_feedback", "")
            r = self.llm.call("Test Author", "tests", tier="strong", instruction=d.instruction,
                              source=self.source_for(files),
                              feedback=(f"YOUR PREVIOUS TEST MODULE HAD PROBLEMS — fix them:\n{fb}" if fb else ""))
            fname = f"test_feature_{c.id.replace('-', '_')}.py"
            d.feature_tests = {fname: r["content"]}
            g = gate1(self.cfg, d, self.ex, self.baseline)
            d.history.append({"step": "gate1", "round": rnd, "pass": g["pass"],
                              "failing_with_solution": g.get("failing_with_solution", []),
                              "passing_on_base": g.get("passing_on_base", []), "error": g.get("error", "")})
            if g["pass"]:
                st["tests"] = d.feature_tests
                st["f2p"] = g["f2p"]
                st["gate1"] = {k: v for k, v in g.items() if k != "log_tail"}
                self.save()
                break
            # Decide who is wrong. Tests that pass on base are not F2P: ask to make them feature-specific.
            problems = []
            if g.get("error"):
                problems.append(f"Collection/structure error: {g['error']}\n{g.get('log_tail', '')[:4000]}")
            if g.get("failing_with_solution"):
                problems.append("These tests FAIL against a correct implementation of the spec. Unless the spec "
                                "clearly requires the asserted behaviour, the test is over-specified or wrong:\n"
                                f"{g['failing_with_solution']}\nFailure output:\n{g.get('log_tail', '')[:5000]}")
            if g.get("passing_on_base"):
                problems.append(f"These tests already PASS on the original code, so they do not test the new "
                                f"feature (rewrite or drop them): {g['passing_on_base']}")
            if g.get("regressions_with_solution"):
                problems.append(f"Regressions: {g['regressions_with_solution'][:10]}")
            if not problems:
                problems.append(f"Too few valid feature tests ({len(g.get('f2p', []))}); write at least 8.")
            st["test_feedback"] = "\n\n".join(problems)
            st["test_round"] = rnd + 1
            # every second failing round, also let the implementer re-check against the spec
            if rnd == 2 and g.get("failing_with_solution"):
                st.pop("patch", None)
                st["impl_round"] = 0
                st["impl_feedback"] = ("Independent acceptance tests derived from the spec fail against your "
                                       f"implementation. Re-read the spec carefully.\n{g.get('log_tail', '')[:5000]}")
                self.save()
                return self.step(d, st)
            self.save()
        d.feature_tests, d.f2p, d.p2p = st["tests"], st["f2p"], self.baseline["passed"]

        # --- Gate 2: flake
        if "gate2" not in st:
            st["gate2"] = gate2(self.cfg, d, self.ex, runs=3)
            self.save()
            if not st["gate2"]["pass"]:
                raise RuntimeError(f"flaky: {st['gate2']}")

        # --- Gate 4: mutation testing (+ one hardening round)
        if "mutation" not in st:
            ms = mutation.generate(self.cfg.work / "base", d.solution_patch, limit=24)
            st["mutation"] = mutation.run_mutants(self.ex, d, ms)
            st["mutation"]["results"] = st["mutation"]["results"][:60]
            self.save()

        # --- Red team
        if "redteam" not in st:
            r = self.llm.call("Red Team", "redteam", tier="strong", temperature=0.6, n="3",
                              instruction=d.instruction, source=self.source_for(files))
            out = []
            for v in r.get("variants", [])[:3]:
                try:
                    p = apply_edits(self.cfg.work / "base", v["edits"])
                except Exception as e:  # noqa: BLE001
                    out.append({"violates": v.get("violates"), "flaw": v.get("flaw"), "invalid": str(e)[:200]})
                    continue
                rw = reward_of(self.ex, d, p)
                out.append({"violates": v.get("violates"), "flaw": v.get("flaw"), "reward": rw, "patch": p})
            st["redteam"] = out
            self.save()

        # --- hardening: surviving mutants / red-team variants that scored 1.0
        mut = st["mutation"]
        escaped = [v for v in st["redteam"] if v.get("reward") == 1.0]
        weak_mut = mut["kill_rate"] is not None and mut["kill_rate"] < 0.8
        if (escaped or weak_mut) and not st.get("hardened"):
            hints = [f"- An implementation with this flaw still passed all your tests: {v['flaw']} "
                     f"(violates {v['violates']})" for v in escaped]
            if weak_mut:
                hints += [f"- A mutant of the reference ({s['op']} at {s['id'].split(':', 1)[0]}) survived"
                          for s in mut["survivors"][:8]]
            st["hardened"] = True
            r = self.llm.call("Test Author", "tests", tier="strong", instruction=d.instruction,
                              source=self.source_for(files),
                              feedback=("Your current tests (below) are correct but too weak. Strengthen them so "
                                        "these wrong implementations fail, testing only spec'd behaviour:\n"
                                        + "\n".join(hints) + "\n\nCURRENT TESTS:\n" + list(d.feature_tests.values())[0]))
            cand = TaskDraft(**{**d.model_dump(), "feature_tests": {list(d.feature_tests)[0]: r["content"]}})
            g = gate1(self.cfg, cand, self.ex, self.baseline)
            d.history.append({"step": "harden", "pass": g["pass"]})
            if g["pass"]:
                cand.f2p = g["f2p"]
                g2 = gate2(self.cfg, cand, self.ex, runs=3)
                if g2["pass"]:
                    st["tests"], st["f2p"], st["gate1"], st["gate2"] = cand.feature_tests, cand.f2p, \
                        {k: v for k, v in g.items() if k != "log_tail"}, g2
                    d.feature_tests, d.f2p = cand.feature_tests, cand.f2p
                    ms = mutation.generate(self.cfg.work / "base", d.solution_patch, limit=24)
                    st["mutation"] = mutation.run_mutants(self.ex, d, ms)
                    st["mutation"]["results"] = st["mutation"]["results"][:60]
                    for v in st["redteam"]:
                        if v.get("patch"):
                            v["reward"] = reward_of(self.ex, d, v["patch"])
            self.save()

        # --- Gate 5: audit (LLM judge + static leakage check)
        if "audit" not in st:
            a = self.llm.call("Auditor", "audit", tier="fast", instruction=d.instruction,
                              tests=list(d.feature_tests.values())[0])
            leaks = [n for n in [*d.feature_tests, *[t.split("::")[-1] for t in d.f2p]] if n in d.instruction]
            a["static_leaks"] = leaks
            st["audit"] = a
            self.save()

        st["status"] = "certified_local"
        st["certified_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.save()

    def draft_from_state(self, c: Candidate, st: dict) -> TaskDraft:
        d = TaskDraft(task_id=f"{self.cfg.key}-{c.id}"[:60], candidate=c)
        if "spec" in st:
            d.instruction, d.requirement_ids = st["spec"]["instruction"], st["spec"]["requirement_ids"]
        d.solution_patch = st.get("patch", "")
        d.feature_tests = st.get("tests", {})
        d.f2p, d.p2p = st.get("f2p", []), self.baseline["passed"]
        mut = st.get("mutation", {})
        red = st.get("redteam", [])
        d.metrics = {
            "files_touched": touched_files(d.solution_patch) if d.solution_patch else [],
            "difficulty_explanation": st.get("spec", {}).get("difficulty_explanation", c.rationale),
            "mutation_kill_rate": mut.get("kill_rate") or 0.0,
            "redteam_detected": f"{sum(1 for v in red if v.get('reward') is not None and v['reward'] < 1.0)}/"
                                f"{sum(1 for v in red if v.get('reward') is not None)}",
            "models": sorted({"gemini:" + m for m in (self.llm_models())}),
        }
        return d

    def llm_models(self):
        from .llm.client import ALL_MODELS_USED
        return set(ALL_MODELS_USED)

    # ----------------------------------------------------------------- driver
    def run(self) -> dict:
        try:
            cands = self.ideate()
        except PendingLLM:
            self.save()
            return {"pending": len(self.llm.pending), "certified": 0}
        drafts = self.state["drafts"]
        certified = [cid for cid, st in drafts.items() if st.get("status") == "certified_local"]
        active = []
        for c in cands:
            if self.llm.mode == "replay" and c.id not in drafts:
                continue  # replay only re-derives drafts that were recorded
            st = drafts.setdefault(c.id, {})
            if st.get("status") in ("certified_local", "failed", "stopped"):
                continue
            if len(certified) + len(active) >= self.parallel:
                break
            active.append(c)
        for c in active:
            st = drafts[c.id]
            d = self.draft_from_state(c, st)
            try:
                self.step(d, st)
                log(f"[{c.id}] CERTIFIED (local gates)")
            except PendingLLM:
                log(f"[{c.id}] waiting for LLM")
            except (LLMError, RuntimeError, KeyError, TypeError, ValueError) as e:
                st.setdefault("errors", []).append(f"{type(e).__name__}: {str(e)[:600]}")
                if isinstance(e, LLMError) and "invalid JSON" in str(e) and len(st["errors"]) < 3:
                    log(f"[{c.id}] retryable: {e}")
                else:
                    st["status"] = "failed"
                    log(f"[{c.id}] FAILED: {e}")
                    traceback.print_exc()
            st["history"] = st.get("history", []) + d.history
            self.save()
        certified = [cid for cid, st in drafts.items() if st.get("status") == "certified_local"]
        return {"pending": len(self.llm.pending), "certified": len(certified), "certified_ids": certified,
                "failed": [cid for cid, st in drafts.items() if st.get("status") == "failed"]}
