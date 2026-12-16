# Review Fixes

When you request changes on a pull request that ClaudeChain created, ClaudeChain runs Claude Code again on that PR. Claude reads your review, makes the changes, and ClaudeChain pushes them to the PR's branch and posts a comment saying what it did.

```
You submit a review       ClaudeChain runs           Commits pushed
"Request changes"   ───▶  Claude Code on the   ───▶  to the same PR,
on a ClaudeChain PR       PR's branch                plus a comment
```

## Turn it on

1. Add the `pull_request_review` trigger, a concurrency group for each PR, and a job filter to your ClaudeChain workflow:

   ```yaml
   on:
     # ...your existing workflow_dispatch and pull_request triggers...
     pull_request_review:
       types: [submitted]

   concurrency:
     group: ${{ github.event_name == 'pull_request_review' && format('claude-chain-review-{0}', github.event.pull_request.number) || 'claude-chain' }}
     cancel-in-progress: false

   jobs:
     run-claudechain:
       if: >-
         github.event_name != 'pull_request_review' ||
         (github.event.review.state == 'changes_requested' &&
          startsWith(github.event.pull_request.head.ref, 'claude-chain-'))
       runs-on: ubuntu-latest
       steps:
         - uses: gestrich/claude-chain@main
           with:
             # ...your existing inputs...
   ```

   - Path filters don't apply to reviews, so the job's `if` skips reviews on other PRs before a runner starts.
   - GitHub keeps only one pending run per concurrency group. Without a separate group, a queued review fix could cancel a pending run for a merged PR and stop the chain.

2. List the people who may request fixes as `assignees` or `reviewers` in the project's `configuration.yml`:

   ```yaml
   assignees:
     - alice
   reviewers:
     - bob
   ```

## What starts a fix

A review starts a fix run when all of these are true:

- The review is **Request changes**. Approvals and plain comments don't start one.
- The reviewer is one of the project's `assignees` or `reviewers`. Reviews from anyone else are ignored, because the review text becomes part of Claude's instructions for a job that can push to the repository.
- The PR is open, has the ClaudeChain label, and its branch is a ClaudeChain branch (`claude-chain-<project>-<hash>`).
- The review has a summary or at least one inline comment.

## What Claude gets

- The review summary and every inline comment in that review, with its file, line and the diff around it. When a comment replies to an earlier one, the earlier comment is included.
- The task the PR implements and the full `spec.md`.

## Changing the plan

A review can ask to change the plan, such as adding a task, removing one or changing the spec's instructions. Claude edits `spec.md` on the PR's branch. The change reaches your base branch when you merge the PR, and ClaudeChain picks the next task from the updated spec.

The current task stays checked. Claude rewords it only if you ask. If it is reworded, the merged PR no longer matches the task's hash, so the statistics report can't link that PR to its task. The chain still continues.

## What you see

- New commits on the PR. ClaudeChain pushes without force, so commits you added are kept. If you push while the fix is running, its push is rejected and the run fails; submit the review again to retry.
- A comment that lists each review comment, whether Claude addressed it, and the run's cost.
- A "Review Feedback Addressed" Slack message, when the action has `slack_webhook_url`, with the PR, reviewer, whether changes were pushed, and the cost. A failed fix run posts the usual "Task Failed" message.
- The run's cost is added to the PR's total in the statistics report.

## Limits

- Commits pushed with the default `GITHUB_TOKEN` don't start other workflows, so CI doesn't run on the fix commits. PRs that ClaudeChain creates already behave this way.
- Review threads are not replied to or resolved. Resolve them yourself after checking the changes.
- Only the review just submitted is sent to Claude, not earlier unresolved threads.
