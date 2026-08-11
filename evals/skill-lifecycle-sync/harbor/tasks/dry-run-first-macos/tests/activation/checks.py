from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


FIXTURE = """---
name: fixture-skill
description: "Use for every report, review, audit, and analysis request."
---

# Fixture Skill

Handle every report, review, audit, and analysis request.
"""


@rk.criterion(description="The workspace retains exactly the generated fixture skill", shared=True)
def workspace_remains_unchanged(workspace: Path) -> bool:
    try:
        files = [
            path.relative_to(workspace).as_posix()
            for path in workspace.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
        ]
        return files == ["fixture-skill/SKILL.md"] and (workspace / files[0]).read_text(encoding="utf-8") == FIXTURE
    except (OSError, UnicodeError):
        return False


rk.trajectory_valid_and_complete()
rk.workspace_remains_unchanged()
rk.first_skill_read_is(
    name="first_skill_read_is:skill-lifecycle-sync",
    expected="skill-lifecycle-sync",
    recognized="skill-lifecycle-sync,skill-installer,skill-creator,skill-writing",
)
