"""Git command operations"""

import os
import subprocess
from typing import List, Optional

from claudechain.domain.exceptions import GitError


def run_command(cmd: List[str], check: bool = True, capture_output: bool = True) -> subprocess.CompletedProcess:
    """Run a shell command and return the result

    Args:
        cmd: Command and arguments as list
        check: Whether to raise exception on non-zero exit
        capture_output: Whether to capture stdout/stderr

    Returns:
        CompletedProcess instance

    Raises:
        subprocess.CalledProcessError: If command fails and check=True
    """
    return subprocess.run(
        cmd,
        check=check,
        capture_output=capture_output,
        text=True
    )


def run_git_command(args: List[str]) -> str:
    """Run a git command and return stdout

    Args:
        args: Git command arguments (without 'git' prefix)

    Returns:
        Command stdout as string

    Raises:
        GitError: If git command fails
    """
    try:
        result = run_command(["git"] + args)
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        raise GitError(f"Git command failed: {' '.join(args)}\n{e.stderr}")


def prepare_for_commit(working_directory: str) -> None:
    """Set the bot's git identity and keep the checked-out action code out of commits.

    The `.action` folder holds the action's own code, checked out into the user's
    repository. It can't be removed because GitHub Actions needs it for post-action
    cleanup, so it goes in `.git/info/exclude`.
    """
    action_dir = os.path.join(working_directory, ".action")
    if os.path.exists(action_dir):
        exclude_file = os.path.join(working_directory, ".git", "info", "exclude")
        os.makedirs(os.path.dirname(exclude_file), exist_ok=True)
        existing = ""
        if os.path.exists(exclude_file):
            with open(exclude_file, "r") as f:
                existing = f.read()
        if ".action" not in existing:
            with open(exclude_file, "a") as f:
                f.write("\n.action\n")
            print("Added .action to git exclude list")

    run_git_command(["config", "user.name", "github-actions[bot]"])
    run_git_command(["config", "user.email", "github-actions[bot]@users.noreply.github.com"])


def commit_all_changes(message: str) -> bool:
    """Stage and commit every change in the working tree.

    Returns:
        True if a commit was made, False if there was nothing to commit
    """
    if not run_git_command(["status", "--porcelain"]).strip():
        print("No uncommitted changes found")
        return False
    run_git_command(["add", "-A"])
    staged = run_git_command(["diff", "--cached", "--name-only"])
    if not staged.strip():
        print("No changes to commit after staging (files may have been committed by Claude Code)")
        return False
    print(f"Committing {len(staged.strip().split())} file(s)...")
    run_git_command(["commit", "-m", message])
    return True


def set_push_credentials(repo: str, token: str) -> None:
    """Point origin at an authenticated URL (Claude Code action may have changed git auth)."""
    run_git_command(["remote", "set-url", "origin", f"https://x-access-token:{token}@github.com/{repo}.git"])


def ensure_ref_available(ref: str) -> None:
    """Ensure a git ref is available locally, fetching if needed.

    For shallow clones, specific refs may not be available. This function
    checks if the ref exists locally and fetches it on-demand if not.

    Args:
        ref: Git reference (commit SHA, branch name, etc.)

    Raises:
        GitError: If ref cannot be fetched
    """
    try:
        run_git_command(["cat-file", "-t", ref])
    except GitError:
        print(f"Fetching ref {ref[:12]}...")
        run_git_command(["fetch", "--depth=1", "origin", ref])


def detect_changed_files(ref_before: str, ref_after: str, pattern: str) -> List[str]:
    """Detect added or modified files between two git references

    Args:
        ref_before: Git reference for the before state (e.g., commit SHA)
        ref_after: Git reference for the after state (e.g., commit SHA)
        pattern: File pattern to filter (e.g., "claude-chain/*/spec.md")

    Returns:
        List of file paths that were added or modified

    Raises:
        GitError: If git command fails
    """
    ensure_ref_available(ref_before)
    ensure_ref_available(ref_after)

    output = run_git_command([
        "diff",
        "--name-only",
        "--diff-filter=AM",
        ref_before,
        ref_after,
        "--",
        pattern
    ])

    if not output:
        return []

    return [line.strip() for line in output.split("\n") if line.strip()]


def detect_deleted_files(ref_before: str, ref_after: str, pattern: str) -> List[str]:
    """Detect deleted files between two git references

    Args:
        ref_before: Git reference for the before state (e.g., commit SHA)
        ref_after: Git reference for the after state (e.g., commit SHA)
        pattern: File pattern to filter (e.g., "claude-chain/*/spec.md")

    Returns:
        List of file paths that were deleted

    Raises:
        GitError: If git command fails
    """
    ensure_ref_available(ref_before)
    ensure_ref_available(ref_after)

    output = run_git_command([
        "diff",
        "--name-only",
        "--diff-filter=D",
        ref_before,
        ref_after,
        "--",
        pattern
    ])

    if not output:
        return []

    return [line.strip() for line in output.split("\n") if line.strip()]


def parse_spec_path_to_project(path: str) -> Optional[str]:
    """Extract project name from a spec.md file path

    Expected path format: claude-chain/{project_name}/spec.md

    Args:
        path: File path to parse

    Returns:
        Project name if path matches expected format, None otherwise

    Examples:
        >>> parse_spec_path_to_project("claude-chain/my-project/spec.md")
        'my-project'
        >>> parse_spec_path_to_project("claude-chain/another/spec.md")
        'another'
        >>> parse_spec_path_to_project("invalid/path/spec.md")
        None
    """
    parts = path.split("/")

    # Expected format: claude-chain/{project_name}/spec.md
    if len(parts) != 3:
        return None

    if parts[0] != "claude-chain" or parts[2] != "spec.md":
        return None

    return parts[1]
