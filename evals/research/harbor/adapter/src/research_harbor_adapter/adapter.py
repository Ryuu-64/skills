from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import yaml


TEMPLATE_ROOT = Path(__file__).parent / "task-template"
REPO = Path(__file__).resolve().parents[6]
HARNESS_GUARD = """Isolated research-skill evaluation. Solve only the user request below. Do not
read durable memories, project indexes, AGENTS files, eval cases, rubrics, or
prior baselines. Read a skill only when the request routes to it. Do not modify
files. Respond as you would to the user; do not discuss this evaluation.

"""
MANUAL_REVIEW_EVIDENCE = (
    "requires independent human or source verification; model grader is not authorized"
)


class ResearchHarborAdapter:
    """Expand canonical research cases into independent Harbor tasks."""

    def __init__(self, cases_path: Path, task_dir: Path):
        self.cases_path = Path(cases_path)
        self.task_dir = Path(task_dir)
        suite = yaml.safe_load(self.cases_path.read_text(encoding="utf-8"))
        self.cases = suite.get("cases") if isinstance(suite, dict) else None
        if not isinstance(self.cases, list) or not self.cases:
            raise ValueError(f"{self.cases_path}: cases must be a non-empty list")
        identifiers = [case.get("id") for case in self.cases if isinstance(case, dict)]
        if len(identifiers) != len(self.cases) or any(not value for value in identifiers):
            raise ValueError(f"{self.cases_path}: every case must have a non-empty id")
        if len(identifiers) != len(set(identifiers)):
            raise ValueError(f"{self.cases_path}: duplicate case ids")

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
        sections = [
            """[judge]
judge = "codex"
model = "deepseek-v4-flash"
mode = "batched"
timeout = 300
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
            "suite": "research-behavior",
            "case": case["id"],
            "assertions": rows,
        }

    @staticmethod
    def _render(path: Path, replacements: dict[str, str]) -> None:
        text = path.read_text(encoding="utf-8")
        for key, value in replacements.items():
            text = text.replace(f"__{key}__", value)
        path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))

    def _prepare_task(self, case: dict[str, Any], output_dir: Path) -> None:
        ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
        shutil.copytree(TEMPLATE_ROOT / "common", output_dir, ignore=ignored)
        assertions = case["expected"]["assertions"]
        deterministic = [row["id"] for row in assertions if row["grader"] == "deterministic"]
        replacements = {
            "CASE_ID": case["id"],
            "CASE_KIND": case["kind"],
            "EXPECTED_ACTIVATION": repr(case["expected"]["activation"]),
            "DETERMINISTIC_ASSERTION_IDS": repr(tuple(deterministic)),
        }
        for path in sorted(output_dir.rglob("*")):
            if path.is_file():
                self._render(path, replacements)
        (output_dir / "instruction.md").write_bytes(
            (HARNESS_GUARD + case["prompt"]).replace("\r\n", "\n").encode("utf-8")
        )
        (output_dir / "case.yaml").write_text(
            yaml.safe_dump(self._record(case), allow_unicode=True, sort_keys=False, width=10_000),
            encoding="utf-8",
        )
        tests = output_dir / "tests"
        shutil.copy2(Path(__file__).with_name("contract.py"), tests / "activation/contract.py")
        semantic = self._semantic_judge(assertions)
        if semantic:
            semantic_dir = tests / "semantic"
            semantic_dir.mkdir()
            (semantic_dir / "judge.toml").write_text(semantic, encoding="utf-8")
            (semantic_dir / "prompt.md").write_text(
                (TEMPLATE_ROOT / "semantic-prompt.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        manual = self._manual_review(case)
        if manual:
            (tests / "manual-review.yaml").write_text(
                yaml.safe_dump(manual, allow_unicode=True, sort_keys=False, width=10_000),
                encoding="utf-8",
            )
        skill_root = output_dir / "environment/.agents/skills"
        shutil.copytree(REPO / "research", skill_root / "research", ignore=ignored)
        owner_root = REPO / "evals/research/fixtures/owner-skills"
        for owner in sorted(path for path in owner_root.iterdir() if path.is_dir()):
            shutil.copytree(owner, skill_root / owner.name, ignore=ignored)

    def generate_task(self, case: dict[str, Any], *, overwrite: bool = False) -> bool:
        output_dir = self.task_dir / case["id"]
        if output_dir.exists():
            if not overwrite:
                return False
            shutil.rmtree(output_dir)
        self._prepare_task(case, output_dir)
        return True

    def run(self, *, case_ids: list[str] | None = None, overwrite: bool = False) -> tuple[int, int, int]:
        selected = self.cases
        if case_ids:
            wanted = set(case_ids)
            selected = [case for case in selected if case["id"] in wanted]
            missing = sorted(wanted - {case["id"] for case in selected})
            if missing:
                raise ValueError(f"unknown case ids: {missing}")
        generated = sum(self.generate_task(case, overwrite=overwrite) for case in selected)
        return generated, len(selected) - generated, len(selected)
