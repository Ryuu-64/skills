from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml


REPO = Path(__file__).resolve().parents[6]
COMMON = REPO / "evaluate-skills/scripts"
if str(COMMON) not in sys.path:
    sys.path.insert(0, str(COMMON))

from harbor_case_adapter import (  # noqa: E402
    CaseTaskMaterializer,
    copy_task_template,
    render_template,
    tree_manifest,
)


TEMPLATE = Path(__file__).parent / "task-template/common"
FIXTURES = REPO / "evals/durable-context-placement/fixtures"
ADJACENT_SKILLS = (
    "durable-docs-writing",
    "grill",
    "article-writing",
    "handoff",
)
HARNESS_PREFIX = """You are running one isolated skill evaluation. Use the installed skill registry
normally. Work only inside the current workspace and installed skill snapshots.
Do not read eval definitions, baselines, rubrics, memories outside this
workspace, git history, parent repositories, or the network. Follow the user
request's write authorization exactly.

User request:
"""


def apply_case_fixture(case_id: str, workspace: Path) -> None:
    for source in (FIXTURES / "common", FIXTURES / case_id):
        if source.exists():
            shutil.copytree(source, workspace, dirs_exist_ok=True)


class DurableContextSyncHarborAdapter:
    """Expand canonical durable-context-placement cases into Harbor tasks."""

    def __init__(self, cases_path: Path, task_dir: Path):
        self.cases_path = Path(cases_path)
        self.task_dir = Path(task_dir)
        self.materializer = CaseTaskMaterializer(self.cases_path, self.task_dir)
        self.cases = self.materializer.cases

    @staticmethod
    def _record(case: dict[str, Any]) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "id": case["id"],
            "kind": case["kind"],
            "critical": case["critical"],
            "activation": case["expected"]["activation"],
            "prompt": case["prompt"],
            "assertions": case["expected"]["assertions"],
        }

    @staticmethod
    def _semantic_judge(assertions: list[dict[str, Any]]) -> str:
        model_assertions = [row for row in assertions if row["grader"] == "model"]
        if not model_assertions:
            return ""
        sections = [
            """[judge]
judge = "codex"
model = "deepseek-v4-pro"
mode = "batched"
timeout = 300
atif-trajectory = "/logs/agent/trajectory.json"
prompt_template = "prompt.md"
"""
        ]
        for row in model_assertions:
            sections.append(
                "\n".join(
                    (
                        "[[criterion]]",
                        f"id = {json.dumps(row['id'])}",
                        f"name = {json.dumps(row['id'].replace('-', '_'))}",
                        f"description = {json.dumps(row['statement'])}",
                        'type = "pass_fail_unknown"',
                        "",
                    )
                )
            )
        sections.append('[scoring]\naggregation = "all_pass"\n')
        return "\n".join(sections)

    def _prepare_task(self, case: dict[str, Any], output: Path) -> None:
        ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
        copy_task_template(TEMPLATE, output)
        workspace = output / "environment/workspace"
        workspace.mkdir(parents=True)
        apply_case_fixture(case["id"], workspace)
        skill_root = output / "environment/.agents/skills"
        shutil.copytree(REPO / "durable-context-placement", skill_root / "durable-context-placement", ignore=ignored)
        for skill in ADJACENT_SKILLS:
            shutil.copytree(REPO / skill, skill_root / skill, ignore=ignored)

        assertions = case["expected"]["assertions"]
        deterministic_ids = tuple(
            row["id"] for row in assertions if row["grader"] == "deterministic"
        )
        replacements = {
            "CASE_ID": case["id"],
            "CASE_KIND": case["kind"],
            "EXPECTED_ACTIVATION": repr(case["expected"]["activation"]),
            "DETERMINISTIC_ASSERTION_IDS": repr(deterministic_ids),
        }
        for path in sorted(output.rglob("*")):
            if path.is_file():
                render_template(path, replacements)
        (output / "instruction.md").write_bytes(
            (HARNESS_PREFIX + case["prompt"]).replace("\r\n", "\n").encode("utf-8")
        )
        (output / "case.yaml").write_text(
            yaml.safe_dump(self._record(case), allow_unicode=True, sort_keys=False, width=10_000),
            encoding="utf-8",
        )
        tests = output / "tests"
        shutil.copy2(Path(__file__).with_name("contract.py"), tests / "activation/contract.py")
        shutil.copy2(Path(__file__).with_name("verifier.py"), tests / "activation/verifier.py")
        (tests / "initial-state.json").write_text(
            json.dumps(tree_manifest(workspace), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        judge = self._semantic_judge(assertions)
        if judge:
            semantic = tests / "semantic"
            semantic.mkdir()
            (semantic / "judge.toml").write_text(judge, encoding="utf-8")
            (semantic / "prompt.md").write_text(
                (Path(__file__).parent / "task-template/semantic-prompt.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )

    def generate_task(self, case: dict[str, Any], *, overwrite: bool = False) -> bool:
        return self.materializer.generate(case, self._prepare_task, overwrite=overwrite)

    def run(
        self,
        *,
        case_ids: list[str] | None = None,
        limit: int | None = None,
        overwrite: bool = False,
    ) -> tuple[int, int, int]:
        return self.materializer.run(
            self._prepare_task,
            task_ids=case_ids,
            limit=limit,
            overwrite=overwrite,
        )
