"""Tests for ReviewFixReport"""

from claudechain.domain.cost_breakdown import CostBreakdown
from claudechain.domain.formatters import MarkdownReportFormatter
from claudechain.domain.review_fix_report import ReviewFixReport


def _report(**kwargs):
    defaults = dict(
        pr_number="42",
        project_name="my-project",
        task="Rename the helper",
        reviewer="alice",
        pushed=True,
        summary="Renamed the helper.",
        cost_breakdown=CostBreakdown(main_cost=0.5, summary_cost=0.0),
        repo="owner/repo",
        run_id="123",
    )
    defaults.update(kwargs)
    return ReviewFixReport(**defaults)


def _render(**kwargs):
    return MarkdownReportFormatter().format(_report(**kwargs).build_comment_elements())


def test_comment_reports_pushed_changes_summary_and_cost():
    comment = _render()

    assert "ClaudeChain pushed changes for @alice's review." in comment
    assert "Renamed the helper." in comment
    assert "$0.50" in comment
    assert "https://github.com/owner/repo/actions/runs/123" in comment


def test_comment_reports_no_changes():
    comment = _render(pushed=False)

    assert "ClaudeChain made no changes for @alice's review." in comment


def test_slack_message_links_pr_and_reports_result_and_cost():
    message = _report().build_notification_elements()

    assert "<https://github.com/owner/repo/pull/42|#42>" in message
    assert "my-project" in message
    assert "@alice" in message
    assert "Rename the helper" in message
    assert "Changes pushed" in message
    assert "$0.50" in message


def test_slack_message_reports_no_changes():
    message = _report(pushed=False).build_notification_elements()

    assert "No changes made" in message
