"""Tests for ReviewContext and ReviewComment"""

from claudechain.domain.review_context import ReviewComment, ReviewContext


def _comment(id, review_id, body="Fix this", path="src/app.py", line=10, **extra):
    data = {
        "id": id,
        "pull_request_review_id": review_id,
        "path": path,
        "line": line,
        "body": body,
        "diff_hunk": "@@ -1,3 +1,3 @@\n-old\n+new",
        "user": {"login": "alice"},
    }
    data.update(extra)
    return data


REVIEW = {"id": 7, "state": "CHANGES_REQUESTED", "body": "Two things", "user": {"login": "alice"}}


class TestReviewComment:
    def test_falls_back_to_original_line_when_line_is_outdated(self):
        comment = ReviewComment.from_dict(_comment(1, 7, line=None, original_line=4))

        assert comment.line == 4

    def test_line_range_for_multi_line_comment(self):
        comment = ReviewComment.from_dict(_comment(1, 7, line=12, start_line=10))

        assert comment.line_range == "lines 10-12"

    def test_line_range_for_file_comment(self):
        comment = ReviewComment.from_dict(_comment(1, 7, line=None))

        assert comment.line_range == "file"


class TestReviewContext:
    def test_keeps_only_this_reviews_comments(self):
        context = ReviewContext.from_api(42, REVIEW, [_comment(1, 7), _comment(2, 99)])

        assert [c.id for c in context.comments] == [1]
        assert context.state == "changes_requested"
        assert context.author == "alice"

    def test_collects_parent_of_a_reply(self):
        comments = [_comment(1, 5, body="Rename this"), _comment(2, 7, body="Still not done", in_reply_to_id=1)]

        context = ReviewContext.from_api(42, REVIEW, comments)

        assert [c.id for c in context.replied_to] == [1]
        assert "In reply to alice: Rename this" in context.format_for_prompt()

    def test_has_feedback_with_only_inline_comments(self):
        review = dict(REVIEW, body="")

        context = ReviewContext.from_api(42, review, [_comment(1, 7)])

        assert context.has_feedback

    def test_has_no_feedback_when_empty(self):
        review = dict(REVIEW, body="  ")

        context = ReviewContext.from_api(42, review, [])

        assert not context.has_feedback

    def test_format_for_prompt_includes_body_location_and_hunk(self):
        context = ReviewContext.from_api(42, REVIEW, [_comment(1, 7, body="Use a constant")])

        text = context.format_for_prompt()

        assert "Review summary:\nTwo things" in text
        assert "Comment 1 on src/app.py (line 10):" in text
        assert "+new" in text
        assert "Use a constant" in text
