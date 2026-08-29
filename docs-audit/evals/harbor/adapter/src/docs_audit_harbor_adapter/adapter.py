from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml

from . import contract


REPO = Path(__file__).resolve().parents[6]
COMMON = REPO / "evaluate-skills/assets/harbor"
if str(COMMON) not in sys.path:
    sys.path.insert(0, str(COMMON))

from harbor_case_adapter import (  # noqa: E402
    CaseTaskMaterializer,
    copy_task_template,
    render_template,
    tree_manifest,
)


TEMPLATE_ROOT = Path(__file__).parent / "task-template"


class DocsAuditAdapter:
    """Expand canonical docs-audit cases into independent Harbor tasks."""

    def __init__(self, cases_path: Path, task_dir: Path):
        self.cases_path = Path(cases_path)
        self.task_dir = Path(task_dir)
        self.materializer = CaseTaskMaterializer(self.cases_path, self.task_dir)
        self.cases = self.materializer.cases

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

    def _prepare_task(self, case: dict[str, Any], output_dir: Path) -> None:
        copy_task_template(
            TEMPLATE_ROOT / "common",
            output_dir,
            shared=("core", "test-runner"),
        )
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
                render_template(path, replacements)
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
        return self.materializer.generate(
            case,
            self._prepare_task,
            overwrite=overwrite,
        )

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
