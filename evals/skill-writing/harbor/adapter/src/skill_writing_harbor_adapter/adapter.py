from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import yaml


REPO = Path(__file__).resolve().parents[6]
TEMPLATE = Path(__file__).parent / "task-template/common"
HARNESS_PREFIX = """Answer the following user request now.

Use installed skills normally. Do not inspect eval files, baselines, rubrics,
git history, durable memories, or the parent repository. Do not create or
message user-visible Codex tasks. If the request mentions "this existing skill",
inspect the fixture skill at ./fixture-skill/SKILL.md and its local references.

Complete user request:
"""


def tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }


def write_fixture(workspace: Path) -> None:
    fixture = workspace / "fixture-skill"
    (fixture / "references").mkdir(parents=True)
    (fixture / "evals").mkdir()
    (fixture / "SKILL.md").write_bytes((
        '---\nname: fixture-skill\ndescription: "Use when users ask for fixture reports."\n---\n\n'
        '# Fixture Skill\n\nThis skill says validation matters, but it does not link to its validation\n'
        'reference from the entry path and has no executable runner.\n').encode("utf-8"))
    (fixture / "references/validation.md").write_bytes(
        "# Validation\n\nManual checklist only. No runner, trace, or baseline evidence.\n".encode("utf-8"))
    (fixture / "evals/cases.yaml").write_bytes(
        "schema_version: 1\nsuite: fixture\nskill: fixture-skill\ncases: []\n".encode("utf-8"))
    chinese = workspace / "fixture-chinese-skill"
    (chinese / "references").mkdir(parents=True)
    (chinese / "SKILL.md").write_bytes((
        '---\nname: fixture-chinese-skill\ndescription: "当用户要求形成带证据的调研结论时使用。"\n---\n\n'
        "# 调研结论\n\n先确认问题边界，再比较来源并区分事实、推断和未知。最终输出必须列出\n"
        "结论、证据与仍未解决的问题；来源冲突时不得假装已经证实。\n").encode("utf-8"))
    (chinese / "references/evidence.md").write_bytes(
        "# 证据\n\n优先使用一手来源，并明确标注无法独立验证的结论。\n".encode("utf-8"))


class SkillWritingHarborAdapter:
    def __init__(self, cases_path: Path, task_dir: Path):
        self.cases_path = Path(cases_path)
        self.task_dir = Path(task_dir)
        suite = yaml.safe_load(self.cases_path.read_text(encoding="utf-8"))
        self.cases = suite.get("cases") if isinstance(suite, dict) else None
        if not isinstance(self.cases, list) or not self.cases:
            raise ValueError("cases must be a non-empty list")
        ids = [case.get("id") for case in self.cases if isinstance(case, dict)]
        if len(ids) != len(self.cases) or any(not value for value in ids) or len(ids) != len(set(ids)):
            raise ValueError("case ids must be non-empty and unique")

    @staticmethod
    def _record(case: dict[str, Any]) -> dict[str, Any]:
        return {
            "schema_version": 1, "id": case["id"], "kind": case["kind"],
            "critical": case["critical"], "activation": case["expected"]["activation"],
            "prompt": case["prompt"],
            **({"rubric_positive": case["rubric_positive"]} if "rubric_positive" in case else {}),
            "assertions": case["expected"]["assertions"],
        }

    @staticmethod
    def _judge(case: dict[str, Any]) -> str:
        rows = [row for row in case["expected"]["assertions"] if row["grader"] == "model"]
        if not rows:
            return ""
        parts = ['''[judge]
judge = "codex"
model = "deepseek-v4-flash"
mode = "batched"
timeout = 420
atif-trajectory = "/logs/agent/trajectory.json"
prompt_template = "prompt.md"
''']
        for row in rows:
            parts.append("\n".join((
                "[[criterion]]", f"id = {json.dumps(row['id'])}",
                f"name = {json.dumps(row['id'].replace('-', '_'))}",
                f"description = {json.dumps(row['statement'])}",
                'type = "pass_fail_unknown"',
                f"optional = {'false' if row['critical'] else 'true'}", "",
            )))
        parts.append('[scoring]\naggregation = "required_pass"\n')
        return "\n".join(parts)

    @staticmethod
    def _render(path: Path, replacements: dict[str, str]) -> None:
        text = path.read_text(encoding="utf-8")
        for key, value in replacements.items():
            text = text.replace(f"__{key}__", value)
        path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))

    def _prepare(self, case: dict[str, Any], output: Path) -> None:
        ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
        shutil.copytree(TEMPLATE, output, ignore=ignored)
        deterministic = tuple(
            (row["id"], bool(row["critical"])) for row in case["expected"]["assertions"]
            if row["grader"] == "deterministic"
        )
        replacements = {
            "CASE_ID": case["id"], "CASE_KIND": case["kind"],
            "EXPECTED_ACTIVATION": repr(case["expected"]["activation"]),
            "DETERMINISTIC_ASSERTIONS": repr(deterministic),
        }
        for path in sorted(output.rglob("*")):
            if path.is_file(): self._render(path, replacements)
        workspace = output / "environment/workspace"
        workspace.mkdir(parents=True)
        write_fixture(workspace)
        skills = output / "environment/.agents/skills"
        shutil.copytree(REPO / "skill-writing", skills / "skill-writing", ignore=ignored)
        (output / "instruction.md").write_bytes((HARNESS_PREFIX + case["prompt"] + "\n").encode("utf-8"))
        (output / "case.yaml").write_text(
            yaml.safe_dump(self._record(case), allow_unicode=True, sort_keys=False, width=10_000), encoding="utf-8"
        )
        tests = output / "tests"
        shutil.copy2(Path(__file__).with_name("contract.py"), tests / "activation/contract.py")
        shutil.copy2(Path(__file__).with_name("verifier.py"), tests / "activation/verifier.py")
        (tests / "initial-state.json").write_text(json.dumps(tree_manifest(workspace), indent=2) + "\n", encoding="utf-8")
        optional_programmatic = [
            row["id"] for row in case["expected"]["assertions"]
            if row["grader"] == "deterministic" and not row["critical"]
        ]
        if optional_programmatic:
            (tests / "optional-programmatic-criteria.json").write_text(
                json.dumps(optional_programmatic, indent=2) + "\n", encoding="utf-8"
            )
        judge = self._judge(case)
        if judge:
            semantic = tests / "semantic"; semantic.mkdir()
            (semantic / "judge.toml").write_text(judge, encoding="utf-8")
            (semantic / "prompt.md").write_text((Path(__file__).parent / "task-template/semantic-prompt.md").read_text(encoding="utf-8"), encoding="utf-8")

    def generate_task(self, case: dict[str, Any], *, overwrite: bool = False) -> bool:
        output = self.task_dir / case["id"]
        if output.exists():
            if not overwrite: return False
            shutil.rmtree(output)
        self._prepare(case, output); return True

    def run(self, *, case_ids: list[str] | None = None, overwrite: bool = False) -> tuple[int, int, int]:
        selected = self.cases
        if case_ids:
            wanted = set(case_ids); selected = [case for case in selected if case["id"] in wanted]
            missing = sorted(wanted - {case["id"] for case in selected})
            if missing: raise ValueError(f"unknown case ids: {missing}")
        generated = sum(self.generate_task(case, overwrite=overwrite) for case in selected)
        return generated, len(selected) - generated, len(selected)
