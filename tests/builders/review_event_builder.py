"""Builder for pull_request_review event payloads."""

import json


def review_event(
    state="changes_requested",
    author="alice",
    author_type="User",
    pr_state="open",
    head_ref="claude-chain-my-project-a1b2c3d4",
    base_ref="main",
    labels=("claudechain",),
    head_repo="owner/repo",
    base_repo="owner/repo",
    pr_number=42,
    review_id=1001,
) -> str:
    return json.dumps({
        "action": "submitted",
        "review": {
            "id": review_id,
            "state": state,
            "body": "Please fix",
            "user": {"login": author, "type": author_type},
        },
        "pull_request": {
            "number": pr_number,
            "state": pr_state,
            "labels": [{"name": label} for label in labels],
            "head": {"ref": head_ref, "repo": {"full_name": head_repo}},
            "base": {"ref": base_ref, "repo": {"full_name": base_repo}},
        },
    })
