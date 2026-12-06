"""Pytest plugin: records the final outcome of every test node ID.

Outcome per node: "passed" only if setup, call and teardown all succeeded;
"skipped", "xfailed" or "failed" otherwise. Collection errors are recorded per
file under the key "<file>::<collection>". Written to $TASKFORGE_REPORT.
"""
from __future__ import annotations

import json
import os

_outcomes: dict[str, str] = {}


def pytest_runtest_logreport(report):
    nid = report.nodeid
    prev = _outcomes.get(nid)
    if report.failed:
        _outcomes[nid] = "failed"
    elif report.skipped:
        if hasattr(report, "wasxfail"):
            _outcomes[nid] = "xfailed"
        elif prev != "failed":
            _outcomes[nid] = "skipped"
    elif report.passed:
        if report.when == "call" and hasattr(report, "wasxfail"):
            _outcomes[nid] = "xpassed"
        elif prev is None:
            _outcomes[nid] = "passed"


def pytest_collectreport(report):
    if report.failed:
        _outcomes[f"{report.nodeid}::<collection>"] = "failed"


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("TASKFORGE_REPORT")
    if path:
        with open(path, "w") as fh:
            json.dump({"exitstatus": int(exitstatus), "outcomes": _outcomes}, fh, indent=0, sort_keys=True)
