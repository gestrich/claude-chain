"""CLI command that posts the result of a review-fix run on the PR."""

from claudechain.domain.cost_breakdown import CostBreakdown
from claudechain.domain.exceptions import GitHubAPIError
from claudechain.domain.formatters import MarkdownReportFormatter
from claudechain.domain.review_fix_report import ReviewFixReport
from claudechain.infrastructure.github.actions import GitHubActionsHelper
from claudechain.infrastructure.github.operations import post_pull_request_comment


def cmd_post_review_fix_comment(
    gh: GitHubActionsHelper,
    repo: str,
    run_id: str,
    pr_number: str,
    project_name: str,
    task: str,
    reviewer: str,
    pushed: bool,
    summary: str,
    main_execution_file: str,
) -> int:
    """Post the comment, and write `cost_breakdown` for the artifact step and
    `slack_message` for the Slack step."""
    try:
        cost_breakdown = CostBreakdown.from_main_execution_file(main_execution_file)
        gh.write_output("cost_breakdown", cost_breakdown.to_json())

        report = ReviewFixReport(
            pr_number=pr_number,
            project_name=project_name,
            task=task,
            reviewer=reviewer,
            pushed=pushed,
            summary=summary,
            cost_breakdown=cost_breakdown,
            repo=repo,
            run_id=run_id,
        )
        comment = MarkdownReportFormatter().format(report.build_comment_elements())
        post_pull_request_comment(repo, int(pr_number), comment)
        gh.write_step_summary(comment)
        gh.write_output("slack_message", report.build_notification_elements())
        print(f"✅ Posted review-fix comment on PR #{pr_number}")
        return 0

    except (GitHubAPIError, ValueError, OSError) as e:
        gh.set_error(f"Posting review-fix comment failed: {str(e)}")
        return 1
