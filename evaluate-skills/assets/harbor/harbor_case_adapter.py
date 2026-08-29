"""Repository-only helpers for specialized Harbor evaluation adapters."""

from __future__ import annotations

import argparse
import hashlib
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml


PrepareTask = Callable[[dict[str, Any], Path], None]
SHARED_TASK_TEMPLATE = Path(__file__).with_name("task-template")


def copy_task_template(
    template: Path,
    output: Path,
    *,
    shared: tuple[str, ...],
) -> None:
    ignored = shutil.ignore_patterns("__pycache__", "*.pyc")
    sources = (
        *(SHARED_TASK_TEMPLATE / name for name in shared),
        template,
    )
    for index, source in enumerate(sources):
        shutil.copytree(
            source,
            output,
            dirs_exist_ok=index > 0,
            ignore=ignored,
        )


def tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }


def render_template(path: Path, replacements: dict[str, str]) -> None:
    text = path.read_text(encoding="utf-8")
    for key, value in replacements.items():
        text = text.replace(f"__{key}__", value)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


class CaseTaskMaterializer:
    def __init__(self, cases_path: Path, output_dir: Path):
        self.output_dir = Path(output_dir)
        suite = yaml.safe_load(Path(cases_path).read_text(encoding="utf-8"))
        self.suite = suite
        self.cases = suite.get("cases") if isinstance(suite, dict) else None
        if not isinstance(self.cases, list) or not self.cases:
            raise ValueError("cases must be a non-empty list")
        ids = [case.get("id") for case in self.cases if isinstance(case, dict)]
        if (
            len(ids) != len(self.cases)
            or any(not value for value in ids)
            or len(ids) != len(set(ids))
        ):
            raise ValueError("case ids must be non-empty and unique")

    def generate(
        self,
        case: dict[str, Any],
        prepare: PrepareTask,
        *,
        overwrite: bool = False,
    ) -> bool:
        output = self.output_dir / case["id"]
        if output.exists():
            if not overwrite:
                return False
            shutil.rmtree(output)
        prepare(case, output)
        return True

    def run(
        self,
        prepare: PrepareTask,
        *,
        task_ids: list[str] | None = None,
        limit: int | None = None,
        overwrite: bool = False,
    ) -> tuple[int, int, int]:
        selected = self.cases
        if task_ids:
            wanted = set(task_ids)
            selected = [case for case in selected if case["id"] in wanted]
            missing = sorted(wanted - {case["id"] for case in selected})
            if missing:
                raise ValueError(f"unknown task ids: {missing}")
        if limit is not None:
            if limit < 0:
                raise ValueError("limit must be non-negative")
            selected = selected[:limit]
        generated = sum(
            self.generate(case, prepare, overwrite=overwrite) for case in selected
        )
        return generated, len(selected) - generated, len(selected)


def run_adapter_cli(
    adapter_type: type,
    *,
    default_cases: Path,
    default_output: Path,
    description: str,
) -> int:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--cases", type=Path, default=default_cases)
    parser.add_argument("--output-dir", type=Path, default=default_output)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--task-ids", nargs="+", default=None)
    parser.add_argument("--case-id", action="append", default=[], help=argparse.SUPPRESS)
    args = parser.parse_args()
    task_ids = [*(args.task_ids or []), *args.case_id] or None
    generated, skipped, selected = adapter_type(args.cases, args.output_dir).run(
        case_ids=task_ids,
        limit=args.limit,
        overwrite=args.overwrite,
    )
    print(
        f"generated={generated} skipped={skipped} selected={selected} "
        f"output={args.output_dir}"
    )
    return 0
