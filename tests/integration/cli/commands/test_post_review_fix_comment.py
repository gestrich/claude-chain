"""Integration tests for the post-review-fix-comment command"""

import json
from unittest.mock import Mock, patch

from claudechain.cli.commands.post_review_fix_comment import cmd_post_review_fix_comment
from claudechain.domain.cost_breakdown import CostBreakdown


def _execution_file(tmp_path, cost):
    path = tmp_path / "exec.json"
    # Haiku 3 input rate is $0.25 per million tokens
    path.write_text(json.dumps({"modelUsage": {"claude-3-haiku-20240307": {"inputTokens": int(cost * 4_000_000)}}}))
    return str(path)


def _run(gh, execution_file, pushed=True):
    return cmd_post_review_fix_comment(
        gh=gh,
        repo="owner/repo",
        run_id="123",
        pr_number="42",
        project_name="my-project",
        task="Rename the helper",
        reviewer="alice",
        pushed=pushed,
        summary="Renamed the helper as asked.",
        main_execution_file=execution_file,
    )


@patch("claudechain.cli.commands.post_review_fix_comment.post_pull_request_comment")
def test_posts_comment_and_outputs_cost(mock_post, tmp_path):
    gh = Mock()

    result = _run(gh, _execution_file(tmp_path, 0.5))

    assert result == 0
    repo, pr_number, body = mock_post.call_args[0]
    assert (repo, pr_number) == ("owner/repo", 42)
    assert "pushed changes for @alice's review" in body
    assert "Renamed the helper as asked." in body
    outputs = {c.args[0]: c.args[1] for c in gh.write_output.call_args_list}
    assert CostBreakdown.from_json(outputs["cost_breakdown"]).main_cost == 0.5
    assert "my-project" in outputs["slack_message"]


@patch("claudechain.cli.commands.post_review_fix_comment.post_pull_request_comment")
def test_fails_without_execution_file(mock_post):
    gh = Mock()

    result = _run(gh, "")

    assert result == 1
    mock_post.assert_not_called()
