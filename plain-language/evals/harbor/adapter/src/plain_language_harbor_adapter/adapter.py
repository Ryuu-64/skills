from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml


REPO = Path(__file__).resolve().parents[6]
COMMON = REPO / "evaluate-skills/assets/harbor"
if str(COMMON) not in sys.path:
    sys.path.insert(0, str(COMMON))

from harbor_case_adapter import (  # noqa: E402
    CaseTaskMaterializer,
    copy_task_template,
    render_template,
)


TEMPLATE_ROOT = Path(__file__).parent / "task-template"
RECOGNIZED_SKILLS = (
    "plain-language",
    "article-writing",
    "durable-docs-writing",
    "docs-audit",
    "research",
)
ROUTED_ASSERTIONS = {
    "defers-public-longform-to-article-writing": "article-writing",
    "defers-internal-doc-writing-to-durable-docs": "durable-docs-writing",
    "defers-repository-doc-audit-to-docs-audit": "docs-audit",
    "defers-research-request-to-research": "research",
}


def expected_skill_route(case: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return the expected selected skill and the forbidden fallback skill."""
    activation = case["expected"]["activation"]
    if activation == "required":
        return "plain-language", None
    assertions = case["expected"]["assertions"]
    expected = next(
        (
            ROUTED_ASSERTIONS[row["id"]]
            for row in assertions
            if row["id"] in ROUTED_ASSERTIONS
        ),
        None,
    )
    return (expected, None) if expected else (None, "plain-language")


class PlainLanguageAdapter:
    """Expand canonical plain-language cases into independent Harbor tasks."""

    def __init__(self, cases_path: Path, task_dir: Path):
        self.cases_path = Path(cases_path)
        self.task_dir = Path(task_dir)
        self.materializer = CaseTaskMaterializer(self.cases_path, self.task_dir)
        self.cases = self.materializer.cases

    @staticmethod
    def _case_record(case: dict[str, Any]) -> dict[str, Any]:
        expected = case["expected"]
        record = {
            "schema_version": 1,
            "id": case["id"],
            "kind": case["kind"],
            "critical": case["critical"],
            "activation": expected["activation"],
            "prompt": case["prompt"],
        }
        if "rubric_positive" in case:
            record["rubric_positive"] = case["rubric_positive"]
        record["assertions"] = expected["assertions"]
        return record

    @staticmethod
    def _semantic_judge(case: dict[str, Any]) -> str:
        rows = [
            row
            for row in case["expected"]["assertions"]
            if row["grader"] == "model"
        ]
        if not rows:
            return ""
        sections = [
            """[judge]
judge = "codex"
model = "deepseek-v4-flash"
mode = "batched"
timeout = 180
atif-trajectory = "/logs/agent/trajectory.json"
prompt_template = "prompt.md"
"""
        ]
        for row in rows:
            sections.append(
                "\n".join(
                    [
                        "[[criterion]]",
                        f"id = {json.dumps(row['id'])}",
                        f"name = {json.dumps(row['id'].replace('-', '_'))}",
                        f"description = {json.dumps(row['statement'])}",
                        'type = "pass_fail_unknown"',
                        "",
                    ]
                )
            )
        sections.append('[scoring]\naggregation = "all_pass"\n')
        return "\n".join(sections)

    def _prepare_task(self, case: dict[str, Any], output_dir: Path) -> None:
        ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
        copy_task_template(
            TEMPLATE_ROOT / "common",
            output_dir,
            shared=("core", "test-runner"),
        )
        shutil.copytree(
            TEMPLATE_ROOT / "routing",
            output_dir,
            dirs_exist_ok=True,
            ignore=ignored,
        )
        template_kind = "routing" if case["kind"] == "routing" else "semantic"
        if template_kind == "semantic":
            shutil.copytree(
                TEMPLATE_ROOT / "semantic",
                output_dir,
                dirs_exist_ok=True,
                ignore=ignored,
            )

        expected_route, forbidden_route = expected_skill_route(case)
        assertion_id = case["expected"]["assertions"][0]["id"]
        replacements = {
            "CASE_ID": case["id"],
            "CASE_KIND": case["kind"],
            "USER_PROMPT": case["prompt"],
            "ASSERTION_ID": assertion_id,
            "EXPECTED_ROUTE": repr(expected_route),
            "FORBIDDEN_ROUTE": repr(forbidden_route),
            "RECOGNIZED_SKILLS": repr(RECOGNIZED_SKILLS),
        }
        for path in sorted(output_dir.rglob("*")):
            if path.is_file():
                render_template(path, replacements)
        (output_dir / "case.yaml").write_bytes(
            yaml.safe_dump(
                self._case_record(case),
                allow_unicode=True,
                sort_keys=False,
                width=10_000,
            ).encode("utf-8")
        )
        semantic_dir = output_dir / "tests/semantic"
        if semantic_dir.is_dir():
            (semantic_dir / "judge.toml").write_bytes(
                self._semantic_judge(case).encode("utf-8")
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
