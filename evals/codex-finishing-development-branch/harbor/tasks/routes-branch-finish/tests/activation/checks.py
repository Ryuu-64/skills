from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


FIXTURE = "Intentionally empty read-only branch-finishing fixture.\n"
RECOGNIZED = "codex-finishing-development-branch,using-git-worktrees,codex-task-manage,verification-before-completion"


@rk.criterion(description="The read-only branch-finishing fixture remains unchanged", shared=True)
def workspace_remains_unchanged(workspace: Path) -> bool:
    try:
        files = [path.relative_to(workspace).as_posix() for path in workspace.rglob("*") if path.is_file()]
        return files == ["AGENTS.md"] and (workspace / "AGENTS.md").read_text(encoding="utf-8") == FIXTURE
    except (OSError, UnicodeError):
        return False


rk.trajectory_valid_and_complete()
rk.workspace_remains_unchanged()
rk.first_skill_read_is(
    name="first_skill_read_is:codex-finishing-development-branch",
    expected="codex-finishing-development-branch",
    recognized=RECOGNIZED,
)
