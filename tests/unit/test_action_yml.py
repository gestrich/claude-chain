"""Checks on the claude-code-action arguments in action.yml."""

import re
from pathlib import Path

import yaml

ACTION_PATH = Path(__file__).parent.parent.parent / "action.yml"


def _claude_args() -> list[str]:
    action = yaml.safe_load(ACTION_PATH.read_text())
    return [
        step["with"]["claude_args"]
        for step in action["runs"]["steps"]
        if step.get("uses", "").startswith("anthropics/claude-code-action")
    ]


def test_every_claude_code_step_sets_allowed_tools():
    args = _claude_args()

    assert len(args) == 2
    assert all("--allowedTools" in a for a in args)


def test_allowed_tools_are_quoted():
    """Claude Code splits an unquoted list at spaces, so `Bash(git commit:*)`
    becomes two broken rules."""
    for args in _claude_args():
        assert re.search(r'--allowedTools "[^"]+"', args), args


def _steps() -> dict:
    action = yaml.safe_load(ACTION_PATH.read_text())
    return {step.get("id", step["name"]): step for step in action["runs"]["steps"]}


def test_task_only_steps_are_skipped_in_review_fix_mode():
    steps = _steps()

    for step_id in ("prepare", "finalize"):
        assert "steps.parse.outputs.mode != 'review_fix'" in steps[step_id]["if"], step_id


def test_review_fix_steps_run_only_in_review_fix_mode():
    steps = _steps()

    assert "steps.parse.outputs.mode == 'review_fix'" in steps["prepare_review"]["if"]
    assert "steps.prepare_review.outputs.ready == 'true'" in steps["finalize_review"]["if"]
    assert "steps.prepare_review.outputs.ready == 'true'" in steps["claude_code"]["if"]


def test_claude_step_takes_prompt_from_either_mode():
    steps = _steps()

    prompt = steps["claude_code"]["with"]["prompt"]
    assert "steps.prepare.outputs.claude_prompt" in prompt
    assert "steps.prepare_review.outputs.claude_prompt" in prompt


def test_review_fix_slack_step_needs_a_message_and_a_webhook():
    steps = _steps()

    condition = steps["Post review fix to Slack"]["if"]
    assert "steps.post_review_comment.outputs.slack_message != ''" in condition
    assert "inputs.slack_webhook_url != ''" in condition
