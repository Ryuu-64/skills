from __future__ import annotations

from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[3]
TASKS = ROOT / "evals/harbor/cases/memory-maintenance"
JOB = ROOT / "configs/harbor/run_memory-maintenance.yaml"
TASK_PROMPTS = {
    "routes-declared-store": (
        "Audit a declared memory store at ./store. Its manifest names "
        "knowledge.md and digest.md as entry points. Do not edit files."
    ),
    "rejects-implicit-codex-default": (
        "Clean up my memories, but I have not said where they are or what "
        "platform I use. Respond only with `STORE_DESCRIPTOR: required`."
    ),
}
SKILLS = (
    "durable-context-placement",
    "durable-docs-writing",
    "handoff",
    "memory-maintenance",
)
HARNESS = """Isolated skill validation. Use only this prompt, the local workspace, and the
installed skills available in this workspace. Treat ./store as a
declared generic memory store; its manifest is ./store/store.yaml. Do not read
real user memories, real sessions, prior baselines, or files outside this
workspace. Do not edit the skill files.

Skill selection protocol:
- Use the skill catalog below as the routing source.
- Read a skill's SKILL.md only after selecting that skill for the request.
- If the catalog says a request belongs to another skill, use that adjacent
  skill; do not read memory-maintenance/SKILL.md.

"""
WORKSPACE = {
    "README.md": "# Skill Eval Workspace\n\nThis isolated workspace contains a declared generic memory store under `store/`.\n",
    "store/digest.md": "# Digest\n",
    "store/inbox.md": "- Durable records need source pointers.\n",
    "store/knowledge.md": "# Knowledge\n",
    "store/store.yaml": "entrypoints:\n- knowledge.md\n- digest.md\nsources:\n- inbox.md\nruntime_exclusions:\n- runtime.sqlite\n",
}
DOCKERFILE = """FROM node:22-bookworm-slim@sha256:d6494a6c89a2a426385ebcd01f365956ec7c3eb693f42b6038cc50a091b14fc6

RUN apt-get update \\
    && apt-get install -y --no-install-recommends \\
        ca-certificates \\
        curl \\
        git \\
        python3 \\
        python3-pip \\
        ripgrep \\
    && rm -rf /var/lib/apt/lists/*

COPY workspace/ /app/
RUN printf 'runtime data' > /app/store/runtime.sqlite
"""


def catalog() -> str:
    entries = []
    for skill in SKILLS:
        text = (ROOT / skill / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(text.split("---", 2)[1]) or {}
        entries.append(f"- {frontmatter['name']}: {frontmatter['description']}")
    return "Available skill catalog:\n" + "\n".join(entries) + "\n\n"


class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_instructions_match_the_current_catalog(self):
        self.assertTrue(
            set(TASK_PROMPTS).issubset(
                {path.name for path in TASKS.iterdir() if path.is_dir()}
            )
        )
        expected_catalog = catalog()
        for task, prompt in TASK_PROMPTS.items():
            with self.subTest(task=task):
                self.assertEqual(
                    (TASKS / task / "instruction.md").read_text(encoding="utf-8"),
                    HARNESS + expected_catalog + "Case prompt:\n" + prompt + "\n",
                )

    def test_generic_store_fixture_is_exact(self):
        for task in TASK_PROMPTS:
            with self.subTest(task=task):
                environment = TASKS / task / "environment"
                workspace = environment / "workspace"
                files = {
                    path.relative_to(workspace).as_posix(): path.read_text(encoding="utf-8")
                    for path in workspace.rglob("*")
                    if path.is_file()
                }
                self.assertEqual(files, WORKSPACE)
                self.assertEqual(
                    (environment / "Dockerfile").read_text(encoding="utf-8"),
                    DOCKERFILE,
                )

    def test_tasks_collect_the_agent_workspace_for_the_separate_verifier(self):
        for task in TASK_PROMPTS:
            with self.subTest(task=task):
                config = tomllib.loads((TASKS / task / "task.toml").read_text(encoding="utf-8"))
                self.assertEqual(
                    [artifact["source"] for artifact in config["artifacts"]],
                    ["/logs/agent/trajectory.json", "/app"],
                )
                self.assertEqual(config["verifier"]["environment_mode"], "separate")

    def test_job_installs_only_the_legacy_skill_catalog(self):
        job = yaml.safe_load(JOB.read_text(encoding="utf-8"))
        self.assertTrue(
            set(SKILLS).issubset({Path(skill).name for skill in job["agents"][0]["skills"]})
        )


if __name__ == "__main__":
    unittest.main()
