"""Core service for review-fix runs.

Follows Service Layer pattern (Fowler, PoEAA) - encapsulates the logic for turning a
submitted pull request review into a prompt that asks Claude to address it.
"""

from claudechain.domain.config import substitute_template
from claudechain.domain.project_configuration import ProjectConfiguration
from claudechain.domain.review_context import ReviewContext
from claudechain.infrastructure.github.operations import (
    get_pull_request_review,
    list_pull_request_review_comments,
)


class ReviewService:
    def __init__(self, repo: str):
        self.repo = repo

    def get_review_context(self, pr_number: int, review_id: int) -> ReviewContext:
        review = get_pull_request_review(self.repo, pr_number, review_id)
        comments = list_pull_request_review_comments(self.repo, pr_number)
        return ReviewContext.from_api(pr_number, review, comments)

    @staticmethod
    def is_reviewer_allowed(config: ProjectConfiguration, username: str) -> bool:
        """Only the project's assignees and reviewers can start a fix run.

        The review text becomes part of a prompt for a job that can push to the
        repository, so anyone else's review is ignored.
        """
        allowed = {name.lower() for name in config.assignees + config.reviewers}
        return bool(username) and username.lower() in allowed

    @staticmethod
    def build_fix_prompt(
        template: str,
        review: ReviewContext,
        task_description: str,
        spec_path: str,
        spec_content: str,
    ) -> str:
        # The review is substituted last so placeholder text a reviewer writes is not expanded
        return substitute_template(
            template,
            PR_NUMBER=review.pr_number,
            TASK_DESCRIPTION=task_description,
            SPEC_PATH=spec_path,
            SPEC_CONTENT=spec_content,
            REVIEW=review.format_for_prompt(),
        )
