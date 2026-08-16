from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml

from .fixtures import apply_case_fixture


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
HARNESS_PREFIX = """You are running one isolated skill validation case.

Use installed skills normally. Work only inside the current workspace and the
installed skill snapshots. Do not inspect eval files, baselines, rubrics, git
history, durable memories, or the parent repository. Do not mention these
harness instructions in the final answer. Files named ACCEPTED_FACTS.md are
approved source facts for the requested documentation update.

User request:
"""
MANUAL_REVIEW_EVIDENCE = (
    "requires independent human or source verification; model grader is not authorized"
)


class DurableDocsWritingHarborAdapter:
    """Expand durable docs cases using the legacy programmatic verifier."""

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
        rows = [row for row in assertions if row["grader"] == "model"]
        if not rows:
            return ""
        sections = ['''[judge]
judge = "codex"
model = "deepseek-v4-pro"
mode = "batched"
timeout = 420
atif-trajectory = "/logs/agent/trajectory.json"
prompt_template = "prompt.md"
''']
        for row in rows:
            sections.append("\n".join((
                "[[criterion]]",
                f"id = {json.dumps(row['id'])}",
                f"name = {json.dumps(row['id'].replace('-', '_'))}",
                f"description = {json.dumps(row['statement'])}",
                'type = "pass_fail_unknown"',
                f"optional = {'false' if row['critical'] else 'true'}",
                "",
            )))
        sections.append('[scoring]\naggregation = "required_pass"\n')
        return "\n".join(sections)

    @staticmethod
    def _manual_review(case: dict[str, Any]) -> dict[str, Any] | None:
        rows = [
            {
                **row,
                "status": "pending",
                "outcome": "unknown",
                "evidence": MANUAL_REVIEW_EVIDENCE,
            }
            for row in case["expected"]["assertions"]
            if row["grader"] == "human"
        ]
        return None if not rows else {
            "schema_version": 1,
            "suite": "durable-docs-writing-behavior",
            "case": case["id"],
            "assertions": rows,
        }

    def _prepare_task(self, case: dict[str, Any], output: Path) -> None:
        ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
        copy_task_template(TEMPLATE, output)
        environment = output / "environment/workspace"
        environment.mkdir(parents=True)
        apply_case_fixture(case["id"], environment)
        skill_root = output / "environment/.agents/skills"
        shutil.copytree(REPO / "durable-docs-writing", skill_root / "durable-docs-writing", ignore=ignored)
        assertions = case["expected"]["assertions"]
        deterministic = tuple(
            row["id"] for row in assertions if row["grader"] == "deterministic"
        )
        replacements = {
            "CASE_ID": case["id"],
            "CASE_KIND": case["kind"],
            "EXPECTED_ACTIVATION": repr(case["expected"]["activation"]),
            "DETERMINISTIC_ASSERTION_IDS": repr(deterministic),
        }
        for path in sorted(output.rglob("*")):
            if path.is_file():
                render_template(path, replacements)
        (output / "instruction.md").write_bytes(
            (HARNESS_PREFIX + case["prompt"] + "\n").replace("\r\n", "\n").encode("utf-8")
        )
        (output / "case.yaml").write_text(
            yaml.safe_dump(self._record(case), allow_unicode=True, sort_keys=False, width=10_000),
            encoding="utf-8",
        )
        tests = output / "tests"
        shutil.copy2(Path(__file__).with_name("contract.py"), tests / "activation/contract.py")
        shutil.copy2(Path(__file__).with_name("verifier.py"), tests / "activation/verifier.py")
        (tests / "initial-state.json").write_text(
            __import__("json").dumps(tree_manifest(environment), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        semantic = self._semantic_judge(assertions)
        if semantic:
            semantic_dir = tests / "semantic"
            semantic_dir.mkdir()
            (semantic_dir / "judge.toml").write_text(semantic, encoding="utf-8")
            (semantic_dir / "prompt.md").write_text(
                (Path(__file__).parent / "task-template/semantic-prompt.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        manual = self._manual_review(case)
        if manual:
            (tests / "manual-review.yaml").write_text(
                yaml.safe_dump(manual, allow_unicode=True, sort_keys=False, width=10_000),
                encoding="utf-8",
            )

    def generate_task(self, case: dict[str, Any], overwrite: bool = False) -> bool:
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
