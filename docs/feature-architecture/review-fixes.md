# Review Fixes

A "Request changes" review on an open ClaudeChain PR starts a run that addresses the review and pushes to the PR's branch. The user guide is [Review Fixes](../feature-guides/review-fixes.md).

## Flow

The same `action.yml` handles task runs and review fixes. `parse-event` writes a `mode` output, `task` or `review_fix`, and each step's `if` picks the steps for that mode.

```
pull_request_review (submitted)
        │
parse-event ── skip? (state, bot, closed, fork, label, branch name)
        │ mode=review_fix, checkout_ref=<PR head branch>
checkout (PR head branch)
        │
prepare-review-fix ── ready=false? (reviewer not on project, empty review)
        │ claude_prompt, allowed_tools, task_*
pre-action script → Claude Code → parse-claude-result → post-action script
        │
finalize-review-fix ── commit leftovers, push without force
        │ pushed=true|false
post-review-fix-comment ── PR comment, cost_breakdown, slack_message
        │
Slack "Review Feedback Addressed" (when slack_webhook_url is set)
        │
create-artifact (REVIEW_ID set) → upload
```

Task-only steps (`prepare`, `finalize`, the PR summary, the "PR Created" Slack message) are skipped in `review_fix` mode. A review fix does no capacity check and no task lookup, and never creates a PR.

## Decisions

| Decision | Reason |
|---|---|
| Trigger on `pull_request_review` `submitted`, state `changes_requested` only | It fires once per review. Approvals and plain comments are not requests for a fix. |
| Require the PR to be open, same-repo, labelled, and on a `claude-chain-<project>-<hash>` branch | Fork PRs get a read-only token. The label and branch name together keep out a human branch that happens to match the pattern. |
| Only the project's `assignees` and `reviewers` can start a fix | The review text becomes part of a prompt for a job with `contents: write`. |
| Push with `git push origin HEAD:<branch>`, never force | `finalize` force-pushes a new branch; here that would destroy commits a reviewer pushed. |
| Claude may edit `spec.md` | A review can ask to change the plan. The edit lands on the base branch at merge, which is when the next task is chosen. |
| Separate concurrency group per PR (in the user's workflow) | GitHub keeps one pending run per group, so a queued review fix could cancel a pending merge run. |
| A fix uploads its own artifact for the PR | `StatisticsService._get_costs_by_pr` adds up every artifact for a PR number, so the report shows one total per PR. |
| Skip reasons are fixed strings | `action.yml` echoes `skip_reason` in a shell step. |

## Review context

`ReviewService.get_review_context` calls `GET /pulls/{n}/reviews/{id}` for the review body and `GET /pulls/{n}/comments` (paginated) for inline comments, keeping those whose `pull_request_review_id` matches. The per-review comments endpoint is not used because it omits `line` and `start_line`. When a comment replies to an earlier one (`in_reply_to_id`), the parent is included so a reply such as "still not fixed" keeps its context.

`ReviewContext.format_for_prompt` renders each comment with its path, line range, diff hunk and body. `ReviewService.build_fix_prompt` fills `resources/prompts/review_fix_prompt.md`, substituting the review last so placeholder text in a review is not expanded.

## Task lookup

The PR branch name holds the task hash. `prepare-review-fix` loads `spec.md` from the checked-out PR branch, where the task is already checked, and finds it with `SpecContent.get_task_by_hash`. If no task matches, the run continues without a task description and no artifact is created, because `TaskMetadata` needs a task index.

## Artifacts

`create-artifact` gets `REVIEW_ID` in review mode. The artifact is named `task-metadata-<project>-<hash>-review-<id>` and its AI task type is `ReviewFix`. It carries the same `pr_number` as the task run's artifact.

## Key files

| File | Purpose |
|---|---|
| `src/claudechain/domain/github_event.py` | Parses the review event; `get_review_fix_skip_reason` |
| `src/claudechain/domain/review_context.py` | `ReviewComment`, `ReviewContext` |
| `src/claudechain/domain/review_fix_report.py` | The PR comment and the Slack message |
| `src/claudechain/services/core/review_service.py` | Review fetching, reviewer check, prompt building |
| `src/claudechain/resources/prompts/review_fix_prompt.md` | Prompt template |
| `src/claudechain/cli/commands/prepare_review_fix.py` | Builds the prompt or skips |
| `src/claudechain/cli/commands/finalize_review_fix.py` | Commits and pushes |
| `src/claudechain/cli/commands/post_review_fix_comment.py` | Posts the result and cost |
