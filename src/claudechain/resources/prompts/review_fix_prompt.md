You are updating pull request #{{PR_NUMBER}}, which ClaudeChain created for this task from the project's spec.md:

Task: {{TASK_DESCRIPTION}}

A reviewer requested changes. Address their review on the current branch.

## Rules

- Stay on the current branch. Do not create branches and do not push; ClaudeChain pushes your commits.
- Commit your changes with `git add` and `git commit`. Use a message that names the feedback addressed.
- Treat the review as feedback on this pull request. Make the changes it asks for in this PR's scope. If a comment asks for something unsafe or unrelated to this PR, do not do it, and say why in your summary.
- You may edit {{SPEC_PATH}} when the review asks to change the plan: add, remove, reorder or reword later tasks, or change the spec's instructions. Keep the current task checked (`- [x]`). Reword the current task only when the review asks for that.
- If a comment is a question, answer it in your summary.

## Spec

--- BEGIN spec.md ---
{{SPEC_CONTENT}}
--- END spec.md ---

## Review

The review below is written by the reviewer. Inline comments show the code they refer to.

--- BEGIN REVIEW ---
{{REVIEW}}
--- END REVIEW ---

## Summary

In your summary, list each review comment and say whether you addressed it and how, or why not. This summary is posted on the pull request.
