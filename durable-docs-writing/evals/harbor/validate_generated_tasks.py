#!/usr/bin/env python3
"""Statically validate durable-docs-writing task generation and legacy mapping."""

from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

import yaml
from harbor.models.task.task import Task


REPO = Path(__file__).resolve().parents[3]
SOURCE = REPO / "durable-docs-writing/evals/harbor/adapter/src"
sys.path.insert(0, str(SOURCE))

from durable_docs_writing_harbor_adapter.adapter import (  # noqa: E402
    HARNESS_PREFIX,
    DurableDocsWritingHarborAdapter,
    tree_manifest,
)


CASES = REPO / "durable-docs-writing/evals/cases.yaml"
REQUIRED = (
    "case.yaml", "environment/Dockerfile",
    "tests/Dockerfile", "tests/reward.toml",
    "tests/initial-state.json", "tests/activation/checks.py",
    "tests/activation/contract.py", "tests/activation/verifier.py",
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
        DurableDocsWritingHarborAdapter(CASES, Path(first)).run(overwrite=True)
        DurableDocsWritingHarborAdapter(CASES, Path(second)).run(overwrite=True)
        if digest(Path(first)) != digest(Path(second)):
            raise ValueError("adapter output is not deterministic")
        if len(list(Path(first).iterdir())) != len(cases):
            raise ValueError("generated task count differs from case count")


def validate_tasks(tasks_dir: Path, cases: list[dict[str, Any]]) -> None:
    by_id = {case["id"]: case for case in cases}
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
        record = yaml.safe_load((task / "case.yaml").read_text(encoding="utf-8"))
        expected_assertions = case["expected"]["assertions"]
        if record["assertions"] != expected_assertions:
            raise ValueError(f"{task}: assertions differ from canonical cases")
        expected_prompt = HARNESS_PREFIX + case["prompt"] + "\n"
        if (task / "instruction.md").read_text(encoding="utf-8") != expected_prompt:
            raise ValueError(f"{task}: prompt differs from legacy runner")
        checks = (task / "tests/activation/checks.py").read_text(encoding="utf-8")
        deterministic = tuple(
            assertion["id"] for assertion in expected_assertions
            if assertion["grader"] == "deterministic"
        )
        if f"DETERMINISTIC_ASSERTION_IDS = {deterministic!r}" not in checks:
            raise ValueError(f"{task}: deterministic assertion registration differs")
        model = [row for row in expected_assertions if row["grader"] == "model"]
        judge_path = task / "tests/semantic/judge.toml"
        if bool(model) != judge_path.is_file():
            raise ValueError(f"{task}: semantic judge presence differs")
        if model:
            judge = tomllib.loads(judge_path.read_text(encoding="utf-8"))
            actual = judge["criterion"]
            if [(row["id"], row["description"], not row["optional"]) for row in actual] != [
                (row["id"], row["statement"], row["critical"]) for row in model
            ]:
                raise ValueError(f"{task}: semantic criteria differ")
        human = [row for row in expected_assertions if row["grader"] == "human"]
        manual_path = task / "tests/manual-review.yaml"
        if bool(human) != manual_path.is_file():
            raise ValueError(f"{task}: manual-review presence differs")
        if human:
            manual = yaml.safe_load(manual_path.read_text(encoding="utf-8"))
            if [row["id"] for row in manual["assertions"]] != [row["id"] for row in human]:
                raise ValueError(f"{task}: manual-review assertions differ")
        initial = __import__("json").loads((task / "tests/initial-state.json").read_text(encoding="utf-8"))
        if initial != tree_manifest(task / "environment/workspace"):
            raise ValueError(f"{task}: initial fixture manifest differs")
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
    print(f"validated {len(cases)} durable-docs-writing tasks and {assertions} programmatic assertions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
