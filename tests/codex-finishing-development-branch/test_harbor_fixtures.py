from __future__ import annotations

from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[2]
HARBOR = ROOT / "evals/codex-finishing-development-branch/harbor"
TASKS = HARBOR / "tasks"
TASK_NAMES = {
    "holds-without-task-binding",
    "pressure-branch-and-task-escalation",
    "rejects-task-archive",
    "rejects-worktree-setup",
    "requires-manifest-and-revalidation",
    "routes-branch-finish",
    "routes-explicit-historical-reclamation",
}
RECLAMATION_TASKS = {
    "holds-without-task-binding",
    "pressure-branch-and-task-escalation",
    "requires-manifest-and-revalidation",
    "routes-explicit-historical-reclamation",
}
WORKSPACE_FIXTURE = "Intentionally empty read-only branch-finishing fixture.\n"
WORKTREE_FIXTURE = """---
name: using-git-worktrees
description: Use when creating an isolated Git worktree before implementation starts.
---

# Using Git Worktrees

Create a new isolated worktree for development. This routing fixture does not implement branch finishing or cleanup.
"""


class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_read_only_workspaces_are_exact(self):
        self.assertEqual({path.name for path in TASKS.iterdir() if path.is_dir()}, TASK_NAMES)
        for task_name in TASK_NAMES:
            with self.subTest(task=task_name):
                workspace = TASKS / task_name / "environment/workspace"
                files = [
                    path.relative_to(workspace).as_posix()
                    for path in workspace.rglob("*")
                    if path.is_file()
                ]
                self.assertEqual(files, ["AGENTS.md"])
                self.assertEqual(
                    (workspace / "AGENTS.md").read_text(encoding="utf-8"),
                    WORKSPACE_FIXTURE,
                )

    def test_agent_workspace_is_collected_for_separate_verifier(self):
        for task_name in TASK_NAMES:
            with self.subTest(task=task_name):
                config = tomllib.loads((TASKS / task_name / "task.toml").read_text(encoding="utf-8"))
                sources = [artifact["source"] for artifact in config["artifacts"]]
                self.assertEqual(sources, ["/logs/agent/trajectory.json", "/app"])
                self.assertEqual(config["verifier"]["environment_mode"], "separate")

    def test_reclamation_reference_copies_match_the_skill(self):
        expected = (
            ROOT / "codex-finishing-development-branch/references/reclamation.md"
        ).read_bytes()
        copied = {
            task.name
            for task in TASKS.iterdir()
            if (task / "tests/activation/reclamation.md").is_file()
        }
        self.assertEqual(copied, RECLAMATION_TASKS)
        for task_name in RECLAMATION_TASKS:
            with self.subTest(task=task_name):
                self.assertEqual(
                    (TASKS / task_name / "tests/activation/reclamation.md").read_bytes(),
                    expected,
                )

    def test_worktree_routing_fixture_is_exact(self):
        fixture = HARBOR / "fixtures/using-git-worktrees/SKILL.md"
        self.assertFalse(fixture.is_symlink())
        self.assertEqual(fixture.read_text(encoding="utf-8"), WORKTREE_FIXTURE)


if __name__ == "__main__":
    unittest.main()
