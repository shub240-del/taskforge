"""TaskForge command-line interface."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import typer

from .config import ROOT, RepoConfig

app = typer.Typer(add_completion=False, help="TaskForge: self-verifying Harbor task factory")


def _executor(cfg: RepoConfig, kind: str):
    from .validate.executor import DockerExecutor, LocalExecutor
    if kind == "docker":
        return DockerExecutor(cfg, f"taskforge/{cfg.key}-env:{cfg.base_commit[:12]}")
    return LocalExecutor(cfg)


@app.command()
def baseline(repo: str = "click"):
    """Stage 1: checkout base_commit, build hermetic assets, certify the baseline."""
    from .repo.prepare import build_assets, certify_baseline, checkout
    from .validate.executor import LocalExecutor
    cfg = RepoConfig.load(repo)
    build_assets(cfg, checkout(cfg))
    d = certify_baseline(cfg, LocalExecutor(cfg))
    typer.echo(f"baseline: {len(d['passed'])} passed, {len(d['skipped'])} skipped")


@app.command()
def generate(repo: str = "click", n: int = 5, mode: str = "auto", parallel: int = 7):
    """Stages 2-7: ideate, author, validate. Exit code 75 = waiting on LLM relay."""
    from .llm.client import LLM
    from .orchestrator import Orchestrator
    cfg = RepoConfig.load(repo)
    o = Orchestrator(cfg, _executor(cfg, "local"), LLM(mode=mode), n=n, parallel_drafts=parallel)
    res = o.run()
    typer.echo(json.dumps(res, indent=1))
    (ROOT / "queue").mkdir(exist_ok=True)
    (ROOT / "queue" / "pending.txt").write_text("\n".join(o.llm.pending) + ("\n" if o.llm.pending else ""))
    if res["pending"]:
        raise typer.Exit(75)


@app.command()
def ingest(responses: Path):
    """Move relay responses into the replay cache."""
    from .llm.client import ingest as _ingest
    typer.echo(f"ingested {_ingest(responses)} responses")


@app.command()
def package(repo: str = "click", n: int = 5):
    """Stage 8: write certified drafts as Harbor task packages into tasks/<repo>/."""
    from .llm.client import LLM
    from .orchestrator import Orchestrator
    from .package.writer import write_package
    cfg = RepoConfig.load(repo)
    o = Orchestrator(cfg, _executor(cfg, "local"), LLM(mode="replay"))
    cands = {c["id"]: c for c in o.state["candidates"]}
    from .config import Candidate
    done = [cid for cid in o.state["selection"]["chosen"] + o.state["selection"]["backups"]
            if o.state["drafts"].get(cid, {}).get("status") == "certified_local"][:n]
    out = ROOT / "tasks" / repo
    for cid in done:
        d = o.draft_from_state(Candidate(**cands[cid]), o.state["drafts"][cid])
        typer.echo(f"packaged {write_package(cfg, d, out)}")


@app.command()
def harbor(repo: str = "click", task: str = "", agents: str = "nop,oracle"):
    """Gate 3: run the exact Harbor validation matrix and record rewards."""
    from .validate.harbor_matrix import run_matrix
    res = run_matrix(RepoConfig.load(repo), task or None, agents.split(","))
    typer.echo(json.dumps(res, indent=1))
    if not all(r["ok"] for r in res.values()):
        raise typer.Exit(1)


@app.command()
def report(repo: str = "click"):
    """Stage 9: metrics.json, validation_matrix.csv and the HTML evidence dashboard."""
    from .report.build import build
    typer.echo(build(RepoConfig.load(repo)))


def main():
    app()


if __name__ == "__main__":
    main()
