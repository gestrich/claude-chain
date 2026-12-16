"""CLI command that pushes a review-fix run's commits to the PR's branch."""

import os

from claudechain.domain.exceptions import ConfigurationError, GitError
from claudechain.infrastructure.git.operations import (
    commit_all_changes,
    prepare_for_commit,
    run_git_command,
    set_push_credentials,
)
from claudechain.infrastructure.github.actions import GitHubActionsHelper


def cmd_finalize_review_fix(
    gh: GitHubActionsHelper,
    repo: str,
    branch_name: str,
    gh_token: str,
) -> int:
    try:
        if not all([repo, branch_name, gh_token]):
            raise ConfigurationError("Missing required inputs for finalize-review-fix")

        prepare_for_commit(os.getcwd())
        commit_all_changes("Address review feedback")

        commits = int(run_git_command(["rev-list", "--count", f"origin/{branch_name}..HEAD"]) or "0")
        if commits == 0:
            print("No changes to push")
            gh.write_output("pushed", "false")
            return 0

        set_push_credentials(repo, gh_token)
        # Never force-push: the reviewer may have pushed commits to this branch
        run_git_command(["push", "origin", f"HEAD:{branch_name}"])
        print(f"✅ Pushed {commits} commit(s) to {branch_name}")
        gh.write_output("pushed", "true")
        return 0

    except (ConfigurationError, GitError) as e:
        gh.set_error(f"Pushing review fix failed: {str(e)}")
        return 1
