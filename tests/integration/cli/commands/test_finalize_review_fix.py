"""Integration tests for the finalize-review-fix command, against a real local git remote"""

import subprocess
from unittest.mock import Mock, patch

import pytest

from claudechain.cli.commands.finalize_review_fix import cmd_finalize_review_fix

BRANCH = "claude-chain-my-project-abcd1234"


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def clone(tmp_path, monkeypatch):
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    seed = tmp_path / "seed"
    git(tmp_path, "clone", str(origin), str(seed))
    git(seed, "config", "user.email", "t@example.com")
    git(seed, "config", "user.name", "t")
    (seed / "app.py").write_text("x = 1\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-m", "initial")
    git(seed, "push", "origin", f"HEAD:{BRANCH}")

    work = tmp_path / "work"
    git(tmp_path, "clone", "--branch", BRANCH, str(origin), str(work))
    monkeypatch.chdir(work)
    return {"origin": origin, "work": work, "seed": seed}


def _run(gh):
    with patch("claudechain.cli.commands.finalize_review_fix.set_push_credentials"):
        return cmd_finalize_review_fix(gh, "owner/repo", BRANCH, "token")


def _outputs(gh):
    return {c.args[0]: c.args[1] for c in gh.write_output.call_args_list}


def test_commits_leftover_changes_and_pushes(clone):
    (clone["work"] / "app.py").write_text("x = 2\n")
    gh = Mock()

    result = _run(gh)

    assert result == 0
    assert _outputs(gh)["pushed"] == "true"
    assert git(clone["origin"], "log", "-1", "--format=%s", BRANCH) == "Address review feedback"


def test_pushes_commits_claude_made(clone):
    (clone["work"] / "app.py").write_text("x = 3\n")
    git(clone["work"], "-c", "user.name=c", "-c", "user.email=c@e", "commit", "-am", "Rename x")
    gh = Mock()

    _run(gh)

    assert git(clone["origin"], "log", "-1", "--format=%s", BRANCH) == "Rename x"


def test_reports_nothing_pushed_without_changes(clone):
    gh = Mock()

    result = _run(gh)

    assert result == 0
    assert _outputs(gh)["pushed"] == "false"


def test_does_not_overwrite_commits_pushed_meanwhile(clone):
    (clone["seed"] / "app.py").write_text("reviewer edit\n")
    git(clone["seed"], "commit", "-am", "Reviewer commit")
    git(clone["seed"], "push", "origin", f"HEAD:{BRANCH}")
    (clone["work"] / "app.py").write_text("x = 2\n")
    gh = Mock()

    result = _run(gh)

    assert result == 1
    assert git(clone["origin"], "log", "-1", "--format=%s", BRANCH) == "Reviewer commit"
