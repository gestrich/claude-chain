"""Integration tests for the prepare-review-fix command"""

from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from claudechain.cli.commands.prepare_review_fix import cmd_prepare_review_fix
from claudechain.domain.spec_content import generate_task_hash

ACTION_PATH = str(Path(__file__).parents[4])
TASK = "Rename the helper"
REVIEW = {"id": 7, "state": "CHANGES_REQUESTED", "body": "Use a clearer name", "user": {"login": "alice"}}


@pytest.fixture
def project_dir(tmp_path, monkeypatch):
    project = tmp_path / "claude-chain" / "my-project"
    project.mkdir(parents=True)
    (project / "spec.md").write_text(f"# Spec\n\n- [x] {TASK}\n- [ ] Next task\n")
    (project / "configuration.yml").write_text("assignees:\n  - alice\n")
    monkeypatch.chdir(tmp_path)
    return project


def _run(gh, review_author="alice"):
    return cmd_prepare_review_fix(
        gh=gh,
        repo="owner/repo",
        project_name="my-project",
        pr_number="42",
        review_id="7",
        review_author=review_author,
        task_hash=generate_task_hash(TASK),
        branch_name="claude-chain-my-project-abcd1234",
        default_allowed_tools="Read,Edit",
        action_path=ACTION_PATH,
    )


def _outputs(gh):
    return {c.args[0]: c.args[1] for c in gh.write_output.call_args_list}


@patch("claudechain.services.core.review_service.list_pull_request_review_comments")
@patch("claudechain.services.core.review_service.get_pull_request_review")
def test_builds_prompt_for_assignees_review(mock_review, mock_comments, project_dir):
    mock_review.return_value = REVIEW
    mock_comments.return_value = [
        {"id": 1, "pull_request_review_id": 7, "path": "a.py", "line": 3, "body": "Rename to load_config", "user": {"login": "alice"}},
    ]
    gh = Mock()

    result = _run(gh)

    outputs = _outputs(gh)
    assert result == 0
    assert outputs["ready"] == "true"
    assert outputs["task_description"] == TASK
    assert outputs["task_index"] == "1"
    assert outputs["allowed_tools"] == "Read,Edit"
    assert outputs["branch_name"] == "claude-chain-my-project-abcd1234"
    prompt = outputs["claude_prompt"]
    assert f"Task: {TASK}" in prompt
    assert "Use a clearer name" in prompt
    assert "Rename to load_config" in prompt
    assert "- [ ] Next task" in prompt


@patch("claudechain.services.core.review_service.get_pull_request_review")
def test_ignores_review_from_someone_not_on_the_project(mock_review, project_dir):
    gh = Mock()

    result = _run(gh, review_author="mallory")

    assert result == 0
    assert _outputs(gh)["ready"] == "false"
    mock_review.assert_not_called()


@patch("claudechain.services.core.review_service.list_pull_request_review_comments")
@patch("claudechain.services.core.review_service.get_pull_request_review")
def test_not_ready_when_review_has_no_comments(mock_review, mock_comments, project_dir):
    mock_review.return_value = dict(REVIEW, body="")
    mock_comments.return_value = []
    gh = Mock()

    _run(gh)

    assert _outputs(gh)["ready"] == "false"


def test_fails_when_spec_is_missing(project_dir):
    (project_dir / "spec.md").unlink()
    gh = Mock()

    result = _run(gh)

    assert result == 1
    gh.set_error.assert_called_once()
