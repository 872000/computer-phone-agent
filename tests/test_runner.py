"""Tests for the Computer/Phone Agent workflow runner (no device needed).

Covers the DryRunBackend path: the sample workflow runs end to end,
unconfirmed destructive steps are blocked and abort the run, confirmed
destructive steps run, and bulky results are truncated out of the log.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.guardrails import is_destructive
from agent.runner import DryRunBackend, WorkflowRunner, _summarize
from agent.workflows import sample_workflow


def _run(workflow):
    runner = WorkflowRunner(DryRunBackend())
    return runner.run(workflow, dry_run=True)


def test_sample_workflow_runs_all_steps_ok():
    outcome = _run(sample_workflow())
    assert outcome["results"] == {
        "open-settings": "ok",
        "read-ui-tree": "ok",
        "screenshot": "ok",
    }, outcome
    assert outcome["totals"] == {"ok": 3}, outcome


def test_unconfirmed_destructive_step_is_blocked_and_aborts():
    workflow = {
        "name": "blocked-delete",
        "steps": [
            {"name": "read-tree", "action": "get_tree"},
            {"name": "wipe-photos", "action": "delete",
             "params": {"target": "photos"}},
            {"name": "never-reached", "action": "get_tree"},
        ],
    }
    outcome = _run(workflow)
    assert outcome["results"]["read-tree"] == "ok"
    assert outcome["results"]["wipe-photos"] == "blocked"
    assert "never-reached" not in outcome["results"], outcome
    assert outcome["totals"].get("blocked") == 1


def test_confirmed_destructive_step_runs():
    workflow = {
        "name": "confirmed-delete",
        "steps": [
            {"name": "wipe-photos", "action": "delete",
             "params": {"target": "photos"}, "confirm": True},
        ],
    }
    outcome = _run(workflow)
    assert outcome["results"]["wipe-photos"] == "ok", outcome


def test_summarize_truncates_long_ui_tree():
    tree = "x" * 500
    out = _summarize({"ok": True, "tree": tree})
    assert out["tree"].startswith("x" * 200)
    assert "truncated 500 chars" in out["tree"]
    assert _summarize({"ok": True, "tree": "short"})["tree"] == "short"


def test_destructive_action_matching_is_case_insensitive():
    assert is_destructive("delete")
    assert is_destructive("Delete")
    assert is_destructive(" DELETE ")
    assert is_destructive("Send_Message")
    assert not is_destructive("get_tree")
