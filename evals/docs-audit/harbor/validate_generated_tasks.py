#!/usr/bin/env python3
"""Statically validate generated docs-audit tasks and legacy mapping."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml
from harbor.models.task.task import Task


REPO = Path(__file__).resolve().parents[3]
ADAPTER_SOURCE = REPO / "evals/docs-audit/harbor/adapter/src"
if str(ADAPTER_SOURCE) not in sys.path:
    sys.path.insert(0, str(ADAPTER_SOURCE))

from docs_audit_harbor_adapter.adapter import DocsAuditAdapter, tree_manifest  # noqa: E402
from docs_audit_harbor_adapter import contract  # noqa: E402


CASES = REPO / "evals/docs-audit/cases.yaml"
REQUIRED_TASK_PATHS = (
    "case.yaml",
    "tests/Dockerfile",
    "tests/reward.toml",
    "tests/initial-state.json",
    "tests/deterministic/checks.py",
    "tests/deterministic/contract.py",
    "tests/deterministic/verifier.py",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks_dir", type=Path)
    return parser.parse_args()


def load_cases() -> list[dict[str, Any]]:
    return contract.load_cases(CASES)["cases"]


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file()):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def expected_record(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "id": case["id"],
        "kind": case["kind"],
        "critical": case["critical"],
        "activation": case["expected"]["activation"],
        "prompt": case["prompt"],
        "assertions": case["expected"]["assertions"],
    }


def validate_deterministic_generation(cases: list[dict[str, Any]]) -> None:
    with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
        DocsAuditAdapter(CASES, Path(first)).run(overwrite=True)
        DocsAuditAdapter(CASES, Path(second)).run(overwrite=True)
        if tree_digest(Path(first)) != tree_digest(Path(second)):
            raise ValueError("docs-audit adapter output is not deterministic")
        if len(list(Path(first).iterdir())) != len(cases):
            raise ValueError("generated task count does not match canonical case count")


def validate_contract_coverage(cases: list[dict[str, Any]]) -> None:
    unknown: list[str] = []
    for case in cases:
        for assertion in case["expected"]["assertions"]:
            result = contract.grade_declared_assertion(
                assertion,
                final="",
                activated=case["expected"]["activation"] == "required",
                workspace_unchanged=True,
                events=[],
            )
            if result["outcome"] == "unknown":
                unknown.append(assertion["id"])
    if unknown:
        raise ValueError(f"assertions without deterministic contract: {unknown}")


def validate_task_structure(tasks_dir: Path, cases: list[dict[str, Any]]) -> None:
    task_dirs = sorted(path for path in tasks_dir.iterdir() if path.is_dir())
    by_id = {case["id"]: case for case in cases}
    if [path.name for path in task_dirs] != sorted(by_id):
        raise ValueError("generated task directories do not match canonical case ids")
    for task_dir in task_dirs:
        case = by_id[task_dir.name]
        missing = [name for name in REQUIRED_TASK_PATHS if not (task_dir / name).is_file()]
        if missing:
            raise ValueError(f"{task_dir}: missing required files: {missing}")
        if not Task.is_valid_dir(task_dir):
            raise ValueError(f"{task_dir}: Harbor task is invalid")
        record = yaml.safe_load((task_dir / "case.yaml").read_text(encoding="utf-8"))
        if record != expected_record(case):
            raise ValueError(f"{task_dir}: case mapping differs from canonical source")
        if (task_dir / "instruction.md").read_text(encoding="utf-8") != contract.build_prompt(case):
            raise ValueError(f"{task_dir}: prompt differs from legacy prompt")
        initial = json.loads((task_dir / "tests/initial-state.json").read_text(encoding="utf-8"))
        if initial != tree_manifest(task_dir / "environment"):
            raise ValueError(f"{task_dir}: fixture manifest differs from generated fixture")
        checks = (task_dir / "tests/deterministic/checks.py").read_text(encoding="utf-8")
        assertion_ids = tuple(row["id"] for row in case["expected"]["assertions"])
        if f"ASSERTION_IDS = {assertion_ids!r}" not in checks:
            raise ValueError(f"{task_dir}: deterministic assertion registration differs")


def main() -> int:
    args = parse_args()
    cases = load_cases()
    identifiers = [case["id"] for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("canonical case ids must be unique")
    validate_contract_coverage(cases)
    validate_deterministic_generation(cases)
    validate_task_structure(args.tasks_dir, cases)
    assertions = sum(len(case["expected"]["assertions"]) for case in cases)
    print(
        f"validated {len(cases)} generated tasks and {assertions} preserved assertions: "
        "deterministic and statically mapped"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
