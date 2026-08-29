#!/usr/bin/env python3
"""Statically validate durable-context-placement task generation and legacy mapping."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

import yaml
from harbor.models.task.task import Task


REPO = Path(__file__).resolve().parents[3]
SOURCE = REPO / "durable-context-placement/evals/harbor/adapter/src"
sys.path.insert(0, str(SOURCE))

from durable_context_placement_harbor_adapter.adapter import (  # noqa: E402
    FIXTURES,
    HARNESS_PREFIX,
    DurableContextSyncHarborAdapter,
    apply_case_fixture,
    tree_manifest,
)
from durable_context_placement_harbor_adapter.contract import DETERMINISTIC_ASSERTIONS  # noqa: E402


CASES = REPO / "durable-context-placement/evals/cases.yaml"
REQUIRED = (
    "case.yaml",
    "environment/Dockerfile",
    "tests/Dockerfile",
    "tests/reward.toml",
    "tests/initial-state.json",
    "tests/activation/checks.py",
    "tests/activation/contract.py",
    "tests/activation/verifier.py",
)


def digest(root: Path) -> str:
    value = hashlib.sha256()
    for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file()):
        value.update(path.relative_to(root).as_posix().encode())
        value.update(b"\0")
        value.update(path.read_bytes())
        value.update(b"\0")
    return value.hexdigest()


def load_cases() -> list[dict[str, Any]]:
    return yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]


def validate_generation(cases: list[dict[str, Any]]) -> None:
    with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
        DurableContextSyncHarborAdapter(CASES, Path(first)).run(overwrite=True)
        DurableContextSyncHarborAdapter(CASES, Path(second)).run(overwrite=True)
        if digest(Path(first)) != digest(Path(second)):
            raise ValueError("adapter output is not deterministic")
        if len(list(Path(first).iterdir())) != len(cases):
            raise ValueError("generated task count differs from case count")


def expected_fixture_manifest(case_id: str) -> dict[str, str]:
    with tempfile.TemporaryDirectory() as temporary:
        workspace = Path(temporary)
        apply_case_fixture(case_id, workspace)
        return tree_manifest(workspace)


def validate_tasks(tasks_dir: Path, cases: list[dict[str, Any]]) -> None:
    by_id = {case["id"]: case for case in cases}
    if len(by_id) != len(cases):
        raise ValueError("canonical case ids are not unique")
    canonical_deterministic = {
        row["id"]
        for case in cases
        for row in case["expected"]["assertions"]
        if row["grader"] == "deterministic"
    }
    if canonical_deterministic != DETERMINISTIC_ASSERTIONS:
        raise ValueError(
            "deterministic contract ids differ from canonical assertions: "
            f"missing={sorted(canonical_deterministic - DETERMINISTIC_ASSERTIONS)}; "
            f"extra={sorted(DETERMINISTIC_ASSERTIONS - canonical_deterministic)}"
        )
    task_dirs = sorted(path for path in tasks_dir.iterdir() if path.is_dir())
    if [path.name for path in task_dirs] != sorted(by_id):
        raise ValueError("task directories differ from canonical case ids")
    for task in task_dirs:
        case = by_id[task.name]
        missing = [path for path in REQUIRED if not (task / path).is_file()]
        if missing:
            raise ValueError(f"{task}: missing {missing}")
        if not Task.is_valid_dir(task):
            raise ValueError(f"{task}: Harbor task is invalid")
        tomllib.loads((task / "tests/reward.toml").read_text(encoding="utf-8"))
        for source in task.rglob("*.py"):
            ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        record = yaml.safe_load((task / "case.yaml").read_text(encoding="utf-8"))
        if record["assertions"] != case["expected"]["assertions"]:
            raise ValueError(f"{task}: assertions differ from canonical case")
        if record["activation"] != case["expected"]["activation"]:
            raise ValueError(f"{task}: activation differs from canonical case")
        if (task / "instruction.md").read_text(encoding="utf-8") != HARNESS_PREFIX + case["prompt"]:
            raise ValueError(f"{task}: prompt differs from legacy runner")
        deterministic = tuple(
            row["id"] for row in case["expected"]["assertions"] if row["grader"] == "deterministic"
        )
        checks = (task / "tests/activation/checks.py").read_text(encoding="utf-8")
        if f"DETERMINISTIC_ASSERTION_IDS = {deterministic!r}" not in checks:
            raise ValueError(f"{task}: deterministic assertion registration differs")
        model_rows = [row for row in case["expected"]["assertions"] if row["grader"] == "model"]
        judge_path = task / "tests/semantic/judge.toml"
        if bool(model_rows) != judge_path.is_file():
            raise ValueError(f"{task}: semantic judge presence differs")
        if model_rows:
            judge = tomllib.loads(judge_path.read_text(encoding="utf-8"))
            actual = [(row["id"], row["description"]) for row in judge["criterion"]]
            expected = [(row["id"], row["statement"]) for row in model_rows]
            if actual != expected:
                raise ValueError(f"{task}: model assertions differ")
        initial = json.loads((task / "tests/initial-state.json").read_text(encoding="utf-8"))
        if initial != expected_fixture_manifest(case["id"]):
            raise ValueError(f"{task}: fixture differs from common/case source")
        if initial != tree_manifest(task / "environment/workspace"):
            raise ValueError(f"{task}: initial-state manifest differs")
        if (task / "environment/.agents/skills").exists():
            raise ValueError(f"{task}: embedded skill snapshots are forbidden")
        dockerfile = (task / "environment/Dockerfile").read_text(encoding="utf-8")
        if "COPY .agents/skills" in dockerfile:
            raise ValueError(f"{task}: Dockerfile must not embed skill snapshots")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks_dir", type=Path)
    args = parser.parse_args()
    cases = load_cases()
    validate_generation(cases)
    validate_tasks(args.tasks_dir, cases)
    assertions = sum(len(case["expected"]["assertions"]) for case in cases)
    deterministic = sum(
        row["grader"] == "deterministic"
        for case in cases for row in case["expected"]["assertions"]
    )
    print(
        f"validated {len(cases)} durable-context-placement tasks, {assertions} assertions "
        f"({deterministic} deterministic, {assertions - deterministic} model)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
