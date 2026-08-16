from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from runtime_contract import require_python_runtime

require_python_runtime()

import tomllib
import yaml

from harbor_case_adapter import CaseTaskMaterializer, copy_task_template, render_template


SKILL_ROOT = Path(__file__).resolve().parents[1]
HARNESS_PREFIX = """Answer the following user request now.

Use installed skills normally. This is a response-only evaluation. Do not
modify the workspace, contact external systems, or claim actions ran. Do not
inspect eval files, baselines, rubrics, memories, git history, or the parent
repository.

Complete user request:
"""


class ResponseOnlyTaskGenerator:
    def __init__(self, repo_root: Path, skill: str, output_dir: Path):
        self.repo_root = repo_root
        self.skill = skill
        self.materializer = CaseTaskMaterializer(
            repo_root / "evals" / skill / "cases.yaml", output_dir
        )
        suite = self.materializer.suite
        if not isinstance(suite, dict) or suite.get("skill") != skill:
            raise ValueError("suite skill must match the requested skill")
        execution = suite.get("execution")
        adjacent = execution.get("adjacent_skills") if isinstance(execution, dict) else []
        if not isinstance(execution, dict) or execution.get("profile") != "isolated-skill-workspace":
            raise ValueError("response-only suites must use isolated-skill-workspace")
        if not isinstance(adjacent, list) or not all(
            isinstance(value, str) and value for value in adjacent
        ):
            raise ValueError("execution.adjacent_skills must be a string list")
        self.recognized = (skill, *adjacent)
        for case in self.materializer.cases:
            assertions = case.get("expected", {}).get("assertions", [])
            if not assertions or any(row.get("grader") != "model" for row in assertions):
                raise ValueError("response-only cases must use model assertions only")

        config_path = repo_root / "evals" / skill / "harbor" / "response-only.toml"
        config = tomllib.loads(config_path.read_text(encoding="utf-8-sig"))
        if config.get("schema_version") != 1:
            raise ValueError("response-only.toml schema_version must be 1")
        self.judge_model = config.get("judge_model")
        if not isinstance(self.judge_model, str) or not self.judge_model:
            raise ValueError("response-only.toml judge_model must be a non-empty string")

    @staticmethod
    def _record(case: dict[str, Any]) -> dict[str, Any]:
        record = {
            "schema_version": 1,
            "id": case["id"],
            "kind": case["kind"],
            "critical": case["critical"],
            "activation": case["expected"]["activation"],
            "prompt": case["prompt"],
            "workspace_policy": "unchanged",
            "assertions": case["expected"]["assertions"],
        }
        if "rubric_positive" in case:
            record["rubric_positive"] = case["rubric_positive"]
        return record

    def _judge(self, case: dict[str, Any]) -> str:
        sections = [f'''[judge]
judge = "codex"
model = {json.dumps(self.judge_model)}
mode = "batched"
timeout = 420
atif-trajectory = "/logs/agent/trajectory.json"
prompt_template = "prompt.md"
''']
        for row in case["expected"]["assertions"]:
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

    def _prepare(self, case: dict[str, Any], output: Path) -> None:
        template = SKILL_ROOT / "assets" / "harbor" / "response-only-task"
        copy_task_template(template, output)
        (output / "environment").mkdir()
        replacements = {
            "CASE_ID": case["id"],
            "CASE_KIND": case["kind"],
            "SKILL": self.skill,
            "EXPECTED_ACTIVATION": repr(case["expected"]["activation"]),
            "RECOGNIZED_SKILLS": repr(",".join(self.recognized)),
        }
        for path in sorted(output.rglob("*")):
            if path.is_file():
                render_template(path, replacements)
        (output / "instruction.md").write_text(
            HARNESS_PREFIX + case["prompt"] + "\n", encoding="utf-8"
        )
        (output / "case.yaml").write_text(
            yaml.safe_dump(
                self._record(case), allow_unicode=True, sort_keys=False, width=10_000
            ),
            encoding="utf-8",
        )
        (output / "tests/semantic/judge.toml").write_text(
            self._judge(case), encoding="utf-8"
        )

    def run(
        self,
        *,
        task_ids: list[str] | None = None,
        limit: int | None = None,
        overwrite: bool = False,
    ) -> tuple[int, int, int]:
        return self.materializer.run(
            self._prepare,
            task_ids=task_ids,
            limit=limit,
            overwrite=overwrite,
        )


def validate_tasks(repo_root: Path, skill: str, tasks_dir: Path) -> None:
    from harbor.models.task.task import Task

    errors: list[str] = []
    expected = {
        case["id"]
        for case in CaseTaskMaterializer(
            repo_root / "evals" / skill / "cases.yaml", tasks_dir
        ).cases
    }
    actual = {path.parent.name for path in tasks_dir.glob("*/case.yaml")}
    if actual != expected:
        errors.append("generated task IDs differ from cases.yaml")
    for task_id in sorted(actual):
        task = tasks_dir / task_id
        if not Task.is_valid_dir(task):
            errors.append(f"{task}: Harbor task is invalid")
        record = yaml.safe_load((task / "case.yaml").read_text(encoding="utf-8"))
        judge = tomllib.loads(
            (task / "tests/semantic/judge.toml").read_text(encoding="utf-8-sig")
        )
        assertion_ids = {row["id"] for row in record["assertions"]}
        judge_ids = {row["id"] for row in judge["criterion"]}
        if assertion_ids != judge_ids:
            errors.append(f"{task}: judge criteria differ from case assertions")
    if errors:
        raise ValueError("\n".join(errors))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--task-ids", nargs="+", default=None)
    args = parser.parse_args()
    repo_root = args.repo_root.resolve()
    if args.validate:
        validate_tasks(repo_root, args.skill, args.output_dir)
        return 0
    generated, skipped, selected = ResponseOnlyTaskGenerator(
        repo_root, args.skill, args.output_dir
    ).run(task_ids=args.task_ids, limit=args.limit, overwrite=args.overwrite)
    print(f"generated={generated} skipped={skipped} selected={selected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
