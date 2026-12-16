"""CLI command that prepares a review-fix run on an open ClaudeChain PR.

Runs after the PR's branch is checked out. Writes `ready=true` and the Claude prompt
when the review should be addressed, or `ready=false` with a notice when it should not.
"""

import os

from claudechain.domain.claude_schemas import get_main_task_schema_json
from claudechain.domain.exceptions import ConfigurationError, GitHubAPIError
from claudechain.domain.project import Project
from claudechain.infrastructure.github.actions import GitHubActionsHelper
from claudechain.infrastructure.repositories.project_repository import ProjectRepository
from claudechain.services.core.review_service import ReviewService


def cmd_prepare_review_fix(
    gh: GitHubActionsHelper,
    repo: str,
    project_name: str,
    pr_number: str,
    review_id: str,
    review_author: str,
    task_hash: str,
    branch_name: str,
    default_allowed_tools: str,
    action_path: str,
) -> int:
    try:
        if not all([repo, project_name, pr_number, review_id, branch_name, action_path]):
            raise ConfigurationError("Missing required inputs for prepare-review-fix")

        project = Project(project_name)
        project_repository = ProjectRepository(repo)
        review_service = ReviewService(repo)

        print("=== Loading project configuration ===")
        config = project_repository.load_local_configuration(project)

        if not ReviewService.is_reviewer_allowed(config, review_author):
            return _not_ready(
                gh,
                f"Review by {review_author} ignored: only the project's assignees and reviewers "
                f"in {project.config_path} can start a fix run",
            )

        spec = project_repository.load_local_spec(project)
        if not spec:
            raise ConfigurationError(f"spec.md not found at '{project.spec_path}'")

        task = spec.get_task_by_hash(task_hash)
        if task:
            print(f"Task {task.index}: {task.description}")
        else:
            print(f"::warning::No task in {project.spec_path} matches hash {task_hash}")

        print(f"\n=== Fetching review {review_id} on PR #{pr_number} ===")
        review = review_service.get_review_context(int(pr_number), int(review_id))
        print(f"Review by {review.author}: {len(review.comments)} inline comment(s)")
        if not review.has_feedback:
            return _not_ready(gh, "Review requested changes but has no comments to address")

        template_path = os.path.join(action_path, "src/claudechain/resources/prompts/review_fix_prompt.md")
        with open(template_path, "r") as f:
            template = f.read()

        task_description = task.description if task else "(task not found in spec.md)"
        prompt = ReviewService.build_fix_prompt(
            template=template,
            review=review,
            task_description=task_description,
            spec_path=project.spec_path,
            spec_content=spec.content,
        )
        print(f"✅ Prompt prepared ({len(prompt)} characters)")

        gh.write_output("ready", "true")
        gh.write_output("claude_prompt", prompt)
        gh.write_output("json_schema", get_main_task_schema_json())
        gh.write_output("allowed_tools", config.get_allowed_tools(default_allowed_tools))
        gh.write_output("project_name", project_name)
        gh.write_output("project_path", project.base_path)
        gh.write_output("branch_name", branch_name)
        gh.write_output("task_description", task.description if task else "")
        gh.write_output("task_index", str(task.index) if task else "")
        gh.write_output("task_hash", task_hash)
        gh.write_output("assignee", config.assignees[0] if config.assignees else "")
        return 0

    except (ConfigurationError, GitHubAPIError) as e:
        gh.set_error(f"Review fix preparation failed: {str(e)}")
        return 1


def _not_ready(gh: GitHubActionsHelper, reason: str) -> int:
    print(f"⏭️  {reason}")
    gh.set_notice(reason)
    gh.write_output("ready", "false")
    gh.write_step_summary(f"## ⏭️ Review fix skipped\n\n{reason}")
    return 0
