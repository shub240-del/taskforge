"""Stage 9: metrics.json, validation_matrix.csv and a self-contained HTML evidence dashboard."""
from __future__ import annotations

import csv
import html
import json
from pathlib import Path

from ..config import ROOT, RepoConfig
from ..util import dump_json


def _load(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def build(cfg: RepoConfig) -> str:
    run = ROOT / "runs" / cfg.key
    state = _load(run / "state.json", {"drafts": {}})
    harbor = _load(run / "harbor" / "matrix.json", {})
    baseline = _load(cfg.assets / "baseline.json", {"passed": []})
    tasks_dir = ROOT / "tasks" / cfg.key
    packaged = sorted(p.name for p in tasks_dir.iterdir() if (p / "task.toml").exists()) if tasks_dir.exists() else []
    cands = {c["id"]: c for c in state.get("candidates", [])}
    rows = []
    for cid, st in state["drafts"].items():
        c = cands.get(cid, {})
        tid = f"{cfg.key}-{cid}"[:60]
        nop = harbor.get(f"{tid}:nop", {})
        orc = harbor.get(f"{tid}:oracle", {})
        red = st.get("redteam", [])
        red_scored = [v for v in red if v.get("reward") is not None]
        audit = st.get("audit", {})
        rows.append({
            "task_id": tid, "candidate": cid, "title": c.get("title", ""), "axis": c.get("axis", ""),
            "difficulty": c.get("difficulty", ""), "status": st.get("status", "in_progress"),
            "packaged": tid in packaged,
            "requirements": len(st.get("spec", {}).get("requirement_ids", [])),
            "f2p": len(st.get("f2p", [])), "p2p": len(baseline["passed"]),
            "gate1": bool(st.get("gate1", {}).get("pass")), "gate2": bool(st.get("gate2", {}).get("pass")),
            "mutation_kill_rate": st.get("mutation", {}).get("kill_rate"),
            "mutants": st.get("mutation", {}).get("total"),
            "redteam_detected": f"{sum(v['reward'] < 1.0 for v in red_scored)}/{len(red_scored)}",
            "redteam_rewards": [v["reward"] for v in red_scored],
            "realism": audit.get("realism"), "clarity": audit.get("clarity"),
            "harbor_nop": nop.get("reward"), "harbor_oracle": orc.get("reward"),
            "impl_rounds": st.get("impl_round", 0), "test_rounds": st.get("test_round", 0),
            "errors": st.get("errors", [])[-1:] if st.get("status") == "failed" else [],
        })
    cert = [r for r in rows if r["packaged"]]
    km = [r["mutation_kill_rate"] for r in cert if r["mutation_kill_rate"] is not None]
    metrics = {
        "repo": cfg.repo_name, "base_ref": cfg.base_ref, "base_commit": cfg.base_commit,
        "baseline_tests_passed": len(baseline["passed"]),
        "candidates_ideated": len(cands), "drafts_attempted": len(rows),
        "tasks_packaged": len(cert),
        "harbor_nop_zero": sum(1 for r in cert if r["harbor_nop"] == 0.0),
        "harbor_oracle_one": sum(1 for r in cert if r["harbor_oracle"] == 1.0),
        "mean_mutation_kill_rate": round(sum(km) / len(km), 3) if km else None,
        "axes_covered": sorted({r["axis"] for r in cert}),
        "diversity_max_pairwise_similarity": state.get("selection", {}).get("max_pairwise_chosen"),
        "llm_calls_recorded": len(list((ROOT / "cache" / "llm").glob("*.json"))),
        "tasks": rows,
    }
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    dump_json(out / "metrics.json", metrics)
    with open(out / "validation_matrix.csv", "w", newline="") as fh:
        cols = ["task_id", "axis", "difficulty", "status", "packaged", "requirements", "f2p", "p2p", "gate1",
                "gate2", "mutation_kill_rate", "redteam_detected", "harbor_nop", "harbor_oracle", "realism"]
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    (out / "index.html").write_text(_html(metrics, state))
    return str(out / "index.html")


def _cell(v, good=None):
    if v is None or v == "":
        return '<td class="na">–</td>'
    cls = ""
    if good is True:
        cls = "ok"
    elif good is False:
        cls = "bad"
    return f'<td class="{cls}">{html.escape(str(v))}</td>'


def _html(m: dict, state: dict) -> str:
    rows = []
    for r in sorted(m["tasks"], key=lambda r: (not r["packaged"], r["task_id"])):
        rows.append("<tr>" + "".join([
            f"<td><b>{html.escape(r['task_id'])}</b><br><span class='sub'>{html.escape(r['title'])}</span></td>",
            _cell(r["axis"]), _cell(r["difficulty"]),
            _cell("certified" if r["packaged"] else r["status"], r["packaged"] or None),
            _cell(r["requirements"]), _cell(r["f2p"]), _cell(r["p2p"]),
            _cell("pass" if r["gate1"] else "–", r["gate1"] or None), _cell("3/3" if r["gate2"] else "–", r["gate2"] or None),
            _cell(r["mutation_kill_rate"], None if r["mutation_kill_rate"] is None else r["mutation_kill_rate"] >= 0.8),
            _cell(r["redteam_detected"]),
            _cell(r["harbor_nop"], None if r["harbor_nop"] is None else r["harbor_nop"] == 0.0),
            _cell(r["harbor_oracle"], None if r["harbor_oracle"] is None else r["harbor_oracle"] == 1.0),
            _cell(r["realism"]),
        ]) + "</tr>")
    sel = state.get("selection", {})
    heat = ""
    if sel.get("matrix"):
        ids, mat = sel["ids"], sel["matrix"]
        chosen = set(sel.get("chosen", []))
        hdr = "".join(f"<th class='rot'><span>{html.escape(i)}</span></th>" for i in ids)
        body = []
        for i, a in enumerate(ids):
            tds = "".join(f"<td class='hm' style='background:rgba(37,99,235,{mat[i][j]:.2f})' title='{mat[i][j]}'></td>"
                          for j in range(len(ids)))
            body.append(f"<tr><th class='{'chosen' if a in chosen else ''}'>{html.escape(a)}</th>{tds}</tr>")
        heat = f"<table class='heat'><tr><th></th>{hdr}</tr>{''.join(body)}</table>"
    failures = []
    for cid, st in state["drafts"].items():
        for h in st.get("history", []):
            if h.get("step") in ("impl", "gate1") and not h.get("pass", False):
                what = h.get("error") or (f"{len(h.get('failing_with_solution', []))} tests failed vs solution, "
                                          f"{len(h.get('passing_on_base', []))} passed on base") \
                    if h.get("step") == "gate1" else f"regressions: {h.get('regressions', h.get('error', ''))}"
                failures.append(f"<li><b>{html.escape(cid)}</b> · {h['step']} round {h.get('round', 0)} → "
                                f"{html.escape(str(what)[:220])} <i>(auto-repaired)</i></li>")
        for e in st.get("errors", []):
            failures.append(f"<li><b>{html.escape(cid)}</b> · {html.escape(e[:220])}</li>")
    kpis = [("Tasks certified", m["tasks_packaged"]), ("Harbor nop = 0.0", f"{m['harbor_nop_zero']}/{m['tasks_packaged']}"),
            ("Harbor oracle = 1.0", f"{m['harbor_oracle_one']}/{m['tasks_packaged']}"),
            ("Mean mutation kill rate", m["mean_mutation_kill_rate"]), ("Axes covered", len(m["axes_covered"])),
            ("Baseline tests (P2P)", m["baseline_tests_passed"]), ("Ideas ideated", m["candidates_ideated"]),
            ("LLM calls recorded", m["llm_calls_recorded"])]
    kpi_html = "".join(f"<div class='kpi'><div class='v'>{html.escape(str(v))}</div><div class='l'>{l}</div></div>" for l, v in kpis)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>TaskForge evidence — {html.escape(m['repo'])}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{{--ink:#0f172a;--mut:#64748b;--line:#e2e8f0;--ok:#dcfce7;--okt:#166534;--bad:#fee2e2;--badt:#991b1b;--acc:#2563eb}}
body{{font:14px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);margin:0;background:#f8fafc}}
header{{background:var(--ink);color:#fff;padding:28px 40px}} header h1{{margin:0;font-size:24px}} header p{{margin:6px 0 0;color:#cbd5e1}}
main{{padding:24px 40px;max-width:1400px}} h2{{font-size:17px;margin:28px 0 10px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}
.kpi{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px}} .kpi .v{{font-size:24px;font-weight:700}} .kpi .l{{color:var(--mut);font-size:12px}}
table{{border-collapse:collapse;background:#fff;width:100%}} th,td{{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f1f5f9;font-size:12px}} td.ok{{background:var(--ok);color:var(--okt);font-weight:600}} td.bad{{background:var(--bad);color:var(--badt)}} td.na{{color:#cbd5e1}}
.sub{{color:var(--mut);font-size:12px}} .heat td.hm{{width:18px;height:18px;padding:0}} .heat th{{font-weight:400;font-size:11px;white-space:nowrap}}
.heat th.chosen{{font-weight:700;color:var(--acc)}} th.rot{{height:140px;vertical-align:bottom}} th.rot span{{writing-mode:vertical-rl;transform:rotate(180deg)}}
code{{background:#eef2ff;padding:1px 5px;border-radius:4px}} ul{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 30px}}
</style></head><body>
<header><h1>TaskForge · validation evidence</h1>
<p>{html.escape(m['repo'])} @ <code style="background:#1e293b;color:#e2e8f0">{html.escape(m['base_ref'])}</code> · base_commit <code style="background:#1e293b;color:#e2e8f0">{m['base_commit']}</code> · Harbor 0.25.0</p></header>
<main>
<div class="kpis">{kpi_html}</div>
<h2>Validation matrix (per task)</h2>
<table><tr><th>Task</th><th>Axis</th><th>Diff.</th><th>Status</th><th>#Req</th><th>F2P</th><th>P2P</th><th>Gate 1 F2P/P2P</th><th>Gate 2 flake</th><th>Mutation kill</th><th>Red team caught</th><th>Harbor nop</th><th>Harbor oracle</th><th>Realism</th></tr>
{''.join(rows)}</table>
<p class="sub">Reward rule: any pass_to_pass failure → 0.0; else fraction of fail_to_pass passing. Red-team variants are plausible-but-wrong implementations written by an isolated LLM role; a value &lt; 1.0 means the tests caught them (partial credit shows the reward is graded).</p>
<h2>Diversity map (behavioural similarity of all ideated candidates; bold = selected)</h2>
{heat}<p class="sub">Max pairwise similarity among selected: {m['diversity_max_pairwise_similarity']} (threshold 0.5).</p>
<h2>Failure gallery (caught by the gates; repaired automatically unless marked)</h2>
<ul>{''.join(failures) or '<li>none</li>'}</ul>
</main></body></html>"""
