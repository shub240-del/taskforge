"""Typed configuration and shared data models."""
from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.0.0"


class RepoConfig(BaseModel):
    key: str
    repo_url: str
    repo_name: str
    base_ref: str
    base_commit: str
    language: str
    package: str
    test_runner: str
    license: str
    adapter: str
    base_image: str
    python_version: str = "3.12"
    test_requirements: list[str] = []
    build_requirements: list[str] = []
    src_dirs: list[str] = []
    test_dir: str = "tests"
    protected_files: list[str] = []
    n_tasks: int = 5
    n_candidates: int = 14
    org: str = "taskforge"

    @classmethod
    def load(cls, key: str) -> "RepoConfig":
        data = yaml.safe_load((ROOT / "configs" / f"{key}.yaml").read_text())
        cfg = cls(**data)
        assert len(cfg.base_commit) == 40, "base_commit must be the full 40-char SHA"
        return cfg

    @property
    def work(self) -> Path:
        return ROOT / "work" / self.key

    @property
    def assets(self) -> Path:
        """Shared, content-addressed build assets for this repo/commit."""
        return self.work / f"assets-{self.base_commit[:12]}"


class Candidate(BaseModel):
    """A feature idea produced by the Architect during ideation."""
    id: str
    title: str
    axis: str
    user_story: str
    api_change: str
    behaviours: list[str]
    files_likely_touched: list[str]
    est_loc: int
    difficulty: str
    novelty_keywords: list[str] = Field(default_factory=list)
    rationale: str = ""


class TaskDraft(BaseModel):
    """Everything needed to package one task."""
    task_id: str
    candidate: Candidate
    instruction: str = ""
    requirement_ids: list[str] = Field(default_factory=list)
    solution_patch: str = ""
    feature_tests: dict[str, str] = Field(default_factory=dict)  # filename -> source
    f2p: list[str] = Field(default_factory=list)
    p2p: list[str] = Field(default_factory=list)
    metrics: dict = Field(default_factory=dict)
    history: list[dict] = Field(default_factory=list)  # repair log
