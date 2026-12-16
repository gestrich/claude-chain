"""Domain models for a submitted pull request review."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ReviewComment:
    """An inline comment on a pull request diff."""

    id: int
    path: str
    body: str
    author: str
    diff_hunk: str = ""
    line: Optional[int] = None
    start_line: Optional[int] = None
    in_reply_to_id: Optional[int] = None

    @classmethod
    def from_dict(cls, data: dict) -> 'ReviewComment':
        """Parse a comment from the GitHub REST API (`GET /pulls/{n}/comments`).

        `line` is None when the comment is on a line the latest diff no longer
        shows; `original_line` is the line it was made on.
        """
        return cls(
            id=data["id"],
            path=data.get("path", ""),
            body=data.get("body") or "",
            author=(data.get("user") or {}).get("login", ""),
            diff_hunk=data.get("diff_hunk") or "",
            line=data.get("line") or data.get("original_line"),
            start_line=data.get("start_line") or data.get("original_start_line"),
            in_reply_to_id=data.get("in_reply_to_id"),
        )

    @property
    def line_range(self) -> str:
        if self.line is None:
            return "file"
        if self.start_line and self.start_line != self.line:
            return f"lines {self.start_line}-{self.line}"
        return f"line {self.line}"


@dataclass
class ReviewContext:
    """A submitted review: its body and the inline comments that belong to it.

    `replied_to` holds the earlier comments that this review's comments reply to,
    so a reply such as "still not fixed" keeps its context.
    """

    pr_number: int
    review_id: int
    author: str
    state: str
    body: str
    comments: List[ReviewComment] = field(default_factory=list)
    replied_to: List[ReviewComment] = field(default_factory=list)

    @classmethod
    def from_api(
        cls,
        pr_number: int,
        review: dict,
        pr_comments: List[dict],
    ) -> 'ReviewContext':
        """Build from `GET /pulls/{n}/reviews/{id}` and all of the PR's review comments."""
        review_id = review["id"]
        all_comments = [ReviewComment.from_dict(c) for c in pr_comments]
        by_id = {c.id: c for c in all_comments}
        own = [
            ReviewComment.from_dict(c)
            for c in pr_comments
            if c.get("pull_request_review_id") == review_id
        ]
        own_ids = {c.id for c in own}
        replied_to = []
        for comment in own:
            parent = by_id.get(comment.in_reply_to_id) if comment.in_reply_to_id else None
            if parent and parent.id not in own_ids and parent not in replied_to:
                replied_to.append(parent)

        return cls(
            pr_number=pr_number,
            review_id=review_id,
            author=(review.get("user") or {}).get("login", ""),
            state=(review.get("state") or "").lower(),
            body=review.get("body") or "",
            comments=own,
            replied_to=replied_to,
        )

    @property
    def has_feedback(self) -> bool:
        return bool(self.body.strip()) or any(c.body.strip() for c in self.comments)

    def format_for_prompt(self) -> str:
        """Render the review as plain text for Claude's prompt."""
        parts = [f"Reviewer: {self.author}"]
        if self.body.strip():
            parts.append(f"Review summary:\n{self.body.strip()}")
        else:
            parts.append("Review summary: (none)")

        by_id = {c.id: c for c in self.replied_to}
        for number, comment in enumerate(self.comments, start=1):
            lines = [f"Comment {number} on {comment.path} ({comment.line_range}):"]
            parent = by_id.get(comment.in_reply_to_id) if comment.in_reply_to_id else None
            if parent:
                lines.append(f"In reply to {parent.author}: {parent.body.strip()}")
            if comment.diff_hunk:
                lines.append(f"```diff\n{comment.diff_hunk}\n```")
            lines.append(comment.body.strip())
            parts.append("\n".join(lines))

        return "\n\n".join(parts)
