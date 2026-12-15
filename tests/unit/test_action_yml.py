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
