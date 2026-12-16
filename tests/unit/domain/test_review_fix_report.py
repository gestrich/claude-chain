"""Tests for ReviewFixReport"""

from claudechain.domain.cost_breakdown import CostBreakdown
from claudechain.domain.formatters import MarkdownReportFormatter
from claudechain.domain.review_fix_report import ReviewFixReport


def _render(**kwargs):
    defaults = dict(
        reviewer="alice",
        pushed=True,
        summary="Renamed the helper.",
        cost_breakdown=CostBreakdown(main_cost=0.5, summary_cost=0.0),
        repo="owner/repo",
        run_id="123",
    )
    defaults.update(kwargs)
    return MarkdownReportFormatter().format(ReviewFixReport(**defaults).build_comment_elements())


def test_comment_reports_pushed_changes_summary_and_cost():
    comment = _render()

    assert "ClaudeChain pushed changes for @alice's review." in comment
    assert "Renamed the helper." in comment
    assert "$0.50" in comment
    assert "https://github.com/owner/repo/actions/runs/123" in comment


def test_comment_reports_no_changes():
    comment = _render(pushed=False)

    assert "ClaudeChain made no changes for @alice's review." in comment
