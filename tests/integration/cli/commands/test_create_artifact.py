"""Integration tests for the create-artifact command"""

import json
from unittest.mock import Mock

from claudechain.cli.commands.create_artifact import cmd_create_artifact
from claudechain.domain.cost_breakdown import CostBreakdown


def _run(gh, review_id=""):
    return cmd_create_artifact(
        gh=gh,
        cost_breakdown_json=CostBreakdown(main_cost=0.4, summary_cost=0.0).to_json(),
        pr_number="42",
        task="Rename the helper",
        task_index="1",
        task_hash="abcd1234",
        project="my-project",
        branch_name="claude-chain-my-project-abcd1234",
        assignee="alice",
        run_id="99",
        review_id=review_id,
    )


def _outputs(gh):
    return {c.args[0]: c.args[1] for c in gh.write_output.call_args_list}


def test_task_run_artifact_records_pr_creation():
    gh = Mock()

    _run(gh)

    outputs = _outputs(gh)
    assert outputs["artifact_name"] == "task-metadata-my-project-abcd1234"
    data = json.loads(open(outputs["artifact_path"]).read())
    assert data["ai_tasks"][0]["type"] == "PRCreation"


def test_review_fix_artifact_has_its_own_name_and_the_same_pr():
    gh = Mock()

    _run(gh, review_id="7")

    outputs = _outputs(gh)
    assert outputs["artifact_name"] == "task-metadata-my-project-abcd1234-review-7"
    data = json.loads(open(outputs["artifact_path"]).read())
    assert data["pr_number"] == 42
    assert data["ai_tasks"][0]["type"] == "ReviewFix"
