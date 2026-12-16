"""Tests for ReviewService"""

from unittest.mock import patch

from claudechain.domain.project import Project
from claudechain.domain.project_configuration import ProjectConfiguration
from claudechain.domain.review_context import ReviewContext
from claudechain.services.core.review_service import ReviewService


def _config(assignees=(), reviewers=()):
    return ProjectConfiguration(project=Project("p"), assignees=list(assignees), reviewers=list(reviewers))


class TestIsReviewerAllowed:
    def test_allows_assignee(self):
        assert ReviewService.is_reviewer_allowed(_config(assignees=["alice"]), "alice")

    def test_allows_reviewer_case_insensitively(self):
        assert ReviewService.is_reviewer_allowed(_config(reviewers=["Bob"]), "bob")

    def test_rejects_anyone_else(self):
        assert not ReviewService.is_reviewer_allowed(_config(assignees=["alice"]), "mallory")

    def test_rejects_when_project_names_nobody(self):
        assert not ReviewService.is_reviewer_allowed(_config(), "alice")


class TestGetReviewContext:
    @patch("claudechain.services.core.review_service.list_pull_request_review_comments")
    @patch("claudechain.services.core.review_service.get_pull_request_review")
    def test_combines_review_and_its_comments(self, mock_review, mock_comments):
        mock_review.return_value = {"id": 7, "state": "CHANGES_REQUESTED", "body": "Fix", "user": {"login": "alice"}}
        mock_comments.return_value = [
            {"id": 1, "pull_request_review_id": 7, "path": "a.py", "line": 3, "body": "here", "user": {"login": "alice"}},
        ]

        context = ReviewService("owner/repo").get_review_context(42, 7)

        mock_review.assert_called_once_with("owner/repo", 42, 7)
        assert context.body == "Fix"
        assert len(context.comments) == 1


class TestBuildFixPrompt:
    def test_substitutes_all_placeholders(self):
        review = ReviewContext(pr_number=42, review_id=7, author="alice", state="changes_requested", body="Rename it")
        template = "PR {{PR_NUMBER}} task {{TASK_DESCRIPTION}} at {{SPEC_PATH}}\n{{SPEC_CONTENT}}\n{{REVIEW}}"

        prompt = ReviewService.build_fix_prompt(template, review, "Do X", "claude-chain/p/spec.md", "- [x] Do X")

        assert "PR 42 task Do X at claude-chain/p/spec.md" in prompt
        assert "- [x] Do X" in prompt
        assert "Rename it" in prompt

    def test_does_not_expand_placeholders_written_in_the_review(self):
        review = ReviewContext(pr_number=42, review_id=7, author="alice", state="changes_requested", body="{{SPEC_CONTENT}}")

        prompt = ReviewService.build_fix_prompt("{{REVIEW}}", review, "Do X", "spec.md", "SECRET SPEC")

        assert "SECRET SPEC" not in prompt
        assert "{{SPEC_CONTENT}}" in prompt
