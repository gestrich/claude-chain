# Plan: review-triggered fix runs for ClaudeChain PRs

Planned by a Fable planning agent and built on 2026-12-15. The design as built is in `docs/feature-architecture/review-fixes.md`. Behaviour of the GitHub API and `claude-code-action` marked "verify" was not checked against live systems.

## Key design decisions

| # | Decision | Reason |
|---|---|---|
| 1 | Trigger on `pull_request_review` with `types: [submitted]` only. | It fires once per submitted review. `pull_request_review_comment` fires once per comment, and `issue_comment` is not a review. |
| 2 | Run only when the review state is `changes_requested`. | Decided 2026-12-15, to keep it simple. |
| 3 | Only act on open, same-repo PRs whose head branch parses with `BranchInfo.from_branch_name` and that carry the `pr_label`. | Requiring both keeps out a human's branch that happens to match the naming pattern. |
| 4 | Skip reviews where `review.user.type == "Bot"`. Require the reviewer to be one of the project's assignees or reviewers in `configuration.yml`. | Decided 2026-12-15. Review text becomes a prompt for a job with `contents: write`. |
| 5 | Use the same `action.yml`. `parse-event` gets a new `mode` output, `task` or `review_fix`. | Users add one trigger and keep one `uses:`. Credentials, model, pre and post scripts, Slack and cost parsing are reused. |
| 6 | Reuse the existing "Run Claude Code" step and add new commands `prepare-review-fix` and `finalize-review-fix`. | `cmd_prepare` and `cmd_finalize` handle capacity, task selection, branch creation, marking the spec, force-pushing and `gh pr create`, and none of that applies to a fix run. |
| 7 | Push with plain `git push`, never `--force`. | A force push would destroy commits that a reviewer pushed to the PR branch. |
| 8 | No capacity check or task lookup. ClaudeChain makes no automatic `spec.md` change, but Claude may edit `spec.md` when the review asks to change the plan. | The PR already holds its slot and already contains the commit that marks the task complete. A reviewer may ask to change the plan itself. |
| 8a | Spec edits made by a fix run reach the base branch only when the PR merges, which is when the next task is chosen. The current task's line stays checked. Claude rewords that line only if the review asks for it. | Tasks are identified by a hash of their description (`generate_task_hash`), and the branch name holds that hash. If the current task is reworded, the merged PR no longer matches any task's hash. The chain still advances, but statistics can't link the PR to its task. |
| 9 | Adding the workflow trigger opts a repo in. There is no per-project switch. | A project with no assignees or reviewers already gets no fix runs. |
| 10 | The fix run gets the same allowed tools as the task run. | A fix needs the same build and test tools. |
| 11 | Review runs use a separate concurrency group for each PR. | GitHub keeps only one pending run per group, so a queued review run could cancel a pending merge run and stop the chain. |
| 11a | A fix run uploads its own `task-metadata` artifact for the PR (named `task-metadata-{project}-{hash}-review-{review_id}`, AI task type `ReviewFix`). | Decided 2026-12-15: statistics shows one total cost per PR. `_get_costs_by_pr` already adds up every artifact for a PR number. |
| 12 | v1 posts one PR comment saying what was addressed and what it cost. It does not reply to or resolve review threads. | Resolving threads needs GraphQL, and the reviewer should be the one to resolve them. |
| 13 | v1 gives Claude only the review just submitted: its body, its inline comments, and the parent comment of any reply. | Collecting earlier unresolved threads also needs GraphQL, so it goes in the same follow-up as decision 12. |

## Token and event limits

- Events created with `GITHUB_TOKEN` do not start workflows, so the bot's own push or comment cannot start another run. The bot filter protects users who run the action with a PAT or a GitHub App token.
- For the same reason, a fix pushed with `GITHUB_TOKEN` does not start CI on the PR. ClaudeChain PRs already behave this way. Document it.
- Fork PRs get a read-only token and no secrets. ClaudeChain PRs are always in the same repo, so skip a PR from a fork.
- `paths: claude-chain/**` does not apply to `pull_request_review`. A job-level `if:` avoids starting a runner for every review in the repo.
- A reply in a review thread also submits a `commented` review, so it starts a fix run too.

## Phases

0. **Plan doc and smoke check.** Add `docs/proposed/2026-12-15-review-fix-trigger.md`. In a scratch repo, check that `anthropics/claude-code-action@v1` runs with an explicit `prompt` on a `pull_request_review` event.
1. **Domain.**
   - `github_event.py`: parse the review event and add the review fields. Add `get_review_fix_skip_reason()`, whose reasons are static strings because `skip_reason` goes into a shell `echo`. `get_checkout_ref` returns the head branch.
   - New `review_context.py` with `ReviewComment` and `ReviewContext`, which has `format_for_prompt()`.
   - New `review_fix_report.py` for the PR comment.
2. **Infrastructure** (`operations.py`): `get_pull_request_review`, `list_pull_request_review_comments` (paginated), and `post_pr_comment`.
3. **Service and prompt.**
   - New `services/core/review_service.py` with `get_review_context` and `build_fix_prompt`. The reviewer check is a pure function of the project configuration.
   - New `resources/prompts/review_fix_prompt.md`. It puts the review between explicit delimiters and tells Claude to stay on the branch and not push. It allows edits to `spec.md` when the review asks to change the plan (adding, removing, reordering or rewording later tasks, or changing the instructions), keeps the current task checked, and rewords the current task only when asked. Claude must also say for each comment whether it was addressed.
   - Reuse the main task's JSON schema; its `summary` becomes the comment body.
4. **CLI.**
   - `parse_event.py`: handle `pull_request_review`.
   - New commands `prepare_review_fix.py`, `finalize_review_fix.py` (pushes without force) and `post_review_fix_comment.py`.
   - Move the git identity and `.action` exclude code out of `cmd_finalize` into `git/operations.py` so both finalize commands share it.
5. **`action.yml`.**
   - Gate the task-only steps on `mode != 'review_fix'`.
   - Widen the conditions on the Claude and pre/post script steps.
   - Add the new steps and the outputs `mode` and `review_fix_pushed`.
6. **Tests.** Unit tests for the domain models, operations and the service. Integration tests for each command, including a rejected push and a run with no changes. Add a builder for review payloads. Defer E2E.
7. **Docs and the repo workflow.** Add a feature guide and a feature architecture page. Update the README, setup, projects, how-it-works, troubleshooting, triggers, github-integration and api-reference pages. Update `.github/workflows/claudechain.yml`.

## Example user workflow

```yaml
on:
  workflow_dispatch: { ... }
  pull_request:
    types: [closed]
    paths: ['claude-chain/**']
  pull_request_review:
    types: [submitted]

concurrency:
  group: ${{ github.event_name == 'pull_request_review' && format('claude-chain-review-{0}', github.event.pull_request.number) || 'claude-chain' }}
  cancel-in-progress: false

jobs:
  run-claudechain:
    if: >-
      github.event_name != 'pull_request_review' ||
      (startsWith(github.event.pull_request.head.ref, 'claude-chain-') &&
       github.event.review.state != 'approved')
    runs-on: ubuntu-latest
    steps:
      - uses: gestrich/claude-chain@v1
        with:
          claude_code_oauth_token: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}
          github_token: ${{ secrets.GITHUB_TOKEN }}
```

## Open questions

- Decided 2026-12-15: only Request changes reviews trigger a fix; only the project's assignees and reviewers can trigger one; statistics shows one total cost per PR.

- Decided 2026-12-15: a fix run may edit `spec.md` when a review asks to change the plan.

1. Should a `commented` review trigger a fix, or only `changes_requested`?
2. Who can trigger a fix: anyone with write access, or only the project's assignees and reviewers?
3. Should fix-run costs appear in statistics? That needs a change to `artifact_service.py`.
4. If the PR merges while a fix run is in progress, the plan fails the run with a clear error and does not retry.
