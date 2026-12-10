"""Eval targets as pytest tests.

    uv run pytest eval/ -v                                       # full run (~15 min), then check
    $env:EVAL_REPORT = "eval/reports/baseline.json"; uv run pytest eval/ -v   # check a saved report

Needs the local stack (Qdrant, Ollama, Langfuse) and an ingested corpus. Not part of CI: the
default `pytest` only collects api/tests and data/seed.

Targets the current phase is not expected to meet are marked xfail with the phase that fixes
them, so the suite is green today and turns XPASS when an improvement lands.
"""

import json
import os
from pathlib import Path

import pytest

from eval.run import TARGETS, check_targets, run


@pytest.fixture(scope="session")
def report() -> dict:
    saved = os.environ.get("EVAL_REPORT")
    if saved:
        return json.loads(Path(saved).read_text(encoding="utf-8"))
    return run(label="pytest")


# Known gaps in Phase 1's pipeline, and the phase planned to close each one.
EXPECTED_GAPS = {
    "access.leaks": "Phase 4: access filter from the verified JWT, inside retrieval",
}


@pytest.mark.parametrize("key", [t[0] for t in TARGETS])
def test_target(report, key, request):
    if key in EXPECTED_GAPS:
        request.applymarker(pytest.mark.xfail(reason=EXPECTED_GAPS[key], strict=False))
    target = next(t for t in check_targets(report["summary"]) if t["key"] == key)
    if target["status"] == "not run":
        pytest.skip(f"{key} was not in this run")
    assert target["status"] == "pass", (
        f"{target['label']}: {target['value']} (target {target['op']} {target['target']})"
    )


def test_no_errors(report):
    errors = {name: part["errors"] for name, part in report["summary"].items() if part["errors"]}
    assert not errors, f"items failed with errors: {errors}"
