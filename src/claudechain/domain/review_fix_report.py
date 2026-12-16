"""Domain model for the PR comment a review-fix run posts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from claudechain.domain.formatters.report_elements import Divider, Header, LabeledValue, Link, Section, TextBlock
from claudechain.domain.formatting import format_usd

if TYPE_CHECKING:
    from claudechain.domain.cost_breakdown import CostBreakdown


@dataclass
class ReviewFixReport:
    pr_number: str
    project_name: str
    task: str
    reviewer: str
    pushed: bool
    summary: str
    cost_breakdown: CostBreakdown
    repo: str
    run_id: str

    @property
    def workflow_url(self) -> str:
        return f"https://github.com/{self.repo}/actions/runs/{self.run_id}"

    @property
    def pr_url(self) -> str:
        return f"https://github.com/{self.repo}/pull/{self.pr_number}"

    def build_notification_elements(self) -> str:
        """Slack message body. The header is a Block Kit block in action.yml."""
        from claudechain.domain.formatters import SlackReportFormatter

        formatter = SlackReportFormatter()
        pr_link = formatter.format_link(Link(f"#{self.pr_number}", self.pr_url))
        lines = [
            formatter.format_labeled_value(LabeledValue("Repo", self.repo)),
            formatter.format_labeled_value(LabeledValue("Project", self.project_name)),
            formatter.format_labeled_value(LabeledValue("PR", pr_link)),
        ]
        if self.reviewer:
            lines.append(formatter.format_labeled_value(LabeledValue("Reviewer", f"@{self.reviewer}")))
        if self.task:
            lines.append(formatter.format_labeled_value(LabeledValue("Task", self.task)))
        result = "Changes pushed" if self.pushed else "No changes made"
        lines.extend([
            formatter.format_labeled_value(LabeledValue("Result", result)),
            formatter.format_labeled_value(LabeledValue("Cost", format_usd(self.cost_breakdown.total_cost))),
        ])
        return "\n".join(lines)

    def build_comment_elements(self) -> Section:
        section = Section()
        section.add(Header("🔧 Review feedback", level=2))
        mention = f"@{self.reviewer}'s" if self.reviewer else "the"
        if self.pushed:
            section.add(TextBlock(f"ClaudeChain pushed changes for {mention} review."))
        else:
            section.add(TextBlock(f"ClaudeChain made no changes for {mention} review."))
        if self.summary.strip():
            section.add(TextBlock(self.summary.strip()))
        section.add(Divider())
        section.add(TextBlock(
            f"*Cost: {format_usd(self.cost_breakdown.total_cost)} • "
            f"[View workflow run]({self.workflow_url})*"
        ))
        return section
