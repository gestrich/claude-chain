"""Domain model for the PR comment a review-fix run posts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from claudechain.domain.formatters.report_elements import Divider, Header, Section, TextBlock
from claudechain.domain.formatting import format_usd

if TYPE_CHECKING:
    from claudechain.domain.cost_breakdown import CostBreakdown


@dataclass
class ReviewFixReport:
    reviewer: str
    pushed: bool
    summary: str
    cost_breakdown: CostBreakdown
    repo: str
    run_id: str

    @property
    def workflow_url(self) -> str:
        return f"https://github.com/{self.repo}/actions/runs/{self.run_id}"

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
