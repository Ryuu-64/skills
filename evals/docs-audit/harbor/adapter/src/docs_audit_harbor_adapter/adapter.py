from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import yaml

from . import contract


TEMPLATE_ROOT = Path(__file__).parent / "task-template"


def tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }


class DocsAuditAdapter:
    """Expand canonical docs-audit cases into independent Harbor tasks."""

    def __init__(self, cases_path: Path, task_dir: Path):
        self.cases_path = Path(cases_path)
        self.task_dir = Path(task_dir)
        self.cases = self._load_cases()

    def _load_cases(self) -> list[dict[str, Any]]:
        suite = contract.load_cases(self.cases_path)
        cases = suite["cases"]
        identifiers = [case.get("id") for case in cases]
        if any(not isinstance(identifier, str) or not identifier for identifier in identifiers):
            raise ValueError(f"{self.cases_path}: every case must have a non-empty id")
        duplicates = sorted(
            identifier for identifier in set(identifiers) if identifiers.count(identifier) > 1
        )
        if duplicates:
            raise ValueError(f"{self.cases_path}: duplicate case ids: {duplicates}")
        return cases

    @staticmethod
    def _case_record(case: dict[str, Any]) -> dict[str, Any]:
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
    def _render(path: Path, replacements: dict[str, str]) -> None:
        rendered = path.read_text(encoding="utf-8")
        for key, value in replacements.items():
            rendered = rendered.replace(f"__{key}__", value)
        path.write_bytes(rendered.replace("\r\n", "\n").encode("utf-8"))

    def _prepare_task(self, case: dict[str, Any], output_dir: Path) -> None:
        ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
        shutil.copytree(TEMPLATE_ROOT / "common", output_dir, ignore=ignored)
        environment = output_dir / "environment"
        environment.mkdir()
        contract.apply_fixture(case["id"], environment)
        tests = output_dir / "tests"
        shutil.copy2(Path(contract.__file__), tests / "deterministic" / "contract.py")
        shutil.copy2(Path(__file__).with_name("verifier.py"), tests / "deterministic" / "verifier.py")
        assertions = case["expected"]["assertions"]
        replacements = {
            "CASE_ID": case["id"],
            "CASE_KIND": case["kind"],
            "EXPECTED_ACTIVATION": repr(case["expected"]["activation"]),
            "ASSERTION_IDS": repr(tuple(row["id"] for row in assertions)),
        }
        for path in sorted(output_dir.rglob("*")):
            if path.is_file():
                self._render(path, replacements)
        (output_dir / "instruction.md").write_bytes(
            contract.build_prompt(case).replace("\r\n", "\n").encode("utf-8")
        )
        (output_dir / "case.yaml").write_bytes(
            yaml.safe_dump(
                self._case_record(case),
                allow_unicode=True,
                sort_keys=False,
                width=10_000,
            ).encode("utf-8")
        )
        (tests / "initial-state.json").write_bytes(
            (json.dumps(tree_manifest(environment), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        )

    def generate_task(self, case: dict[str, Any], *, overwrite: bool = False) -> bool:
        output_dir = self.task_dir / case["id"]
        if output_dir.exists():
            if not overwrite:
                return False
            shutil.rmtree(output_dir)
        self._prepare_task(case, output_dir)
        return True

    def run(
        self,
        *,
        case_ids: list[str] | None = None,
        overwrite: bool = False,
    ) -> tuple[int, int, int]:
        selected = self.cases
        if case_ids:
            wanted = set(case_ids)
            selected = [case for case in selected if case["id"] in wanted]
            missing = sorted(wanted - {case["id"] for case in selected})
            if missing:
                raise ValueError(f"unknown case ids: {missing}")
        generated = sum(self.generate_task(case, overwrite=overwrite) for case in selected)
        return generated, len(selected) - generated, len(selected)
