#!/usr/bin/env python3
"""Statically validate generated research tasks and preserved grader boundaries."""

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
ADAPTER_SOURCE = REPO / "evals/research/harbor/adapter/src"
if str(ADAPTER_SOURCE) not in sys.path:
    sys.path.insert(0, str(ADAPTER_SOURCE))

from research_harbor_adapter.adapter import (  # noqa: E402
    HARNESS_GUARD,
    MANUAL_REVIEW_EVIDENCE,
    ResearchHarborAdapter,
)


CASES = REPO / "evals/research/cases.yaml"
REQUIRED = (
    "case.yaml",
    "environment/Dockerfile",
    "tests/Dockerfile",
    "tests/reward.toml",
    "tests/activation/checks.py",
    "tests/activation/contract.py",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks_dir", type=Path)
    return parser.parse_args()


def load_cases() -> list[dict[str, Any]]:
    return yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]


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
        ResearchHarborAdapter(CASES, Path(first)).run(overwrite=True)
        ResearchHarborAdapter(CASES, Path(second)).run(overwrite=True)
        if tree_digest(Path(first)) != tree_digest(Path(second)):
            raise ValueError("research adapter output is not deterministic")
        if len(list(Path(first).iterdir())) != len(cases):
            raise ValueError("generated task count does not match canonical case count")


def validate_tasks(tasks_dir: Path, cases: list[dict[str, Any]]) -> None:
    by_id = {case["id"]: case for case in cases}
    task_dirs = sorted(path for path in tasks_dir.iterdir() if path.is_dir())
    if [path.name for path in task_dirs] != sorted(by_id):
        raise ValueError("generated task directories do not match canonical case ids")
    for task_dir in task_dirs:
        case = by_id[task_dir.name]
        missing = [relative for relative in REQUIRED if not (task_dir / relative).is_file()]
        if missing:
            raise ValueError(f"{task_dir}: missing required files: {missing}")
        if not Task.is_valid_dir(task_dir):
            raise ValueError(f"{task_dir}: Harbor task is invalid")
        record = yaml.safe_load((task_dir / "case.yaml").read_text(encoding="utf-8"))
        if record != expected_record(case):
            raise ValueError(f"{task_dir}: case mapping differs from canonical source")
        if (task_dir / "instruction.md").read_text(encoding="utf-8") != HARNESS_GUARD + case["prompt"]:
            raise ValueError(f"{task_dir}: instruction differs from legacy prompt")
        assertions = case["expected"]["assertions"]
        deterministic = [row for row in assertions if row["grader"] == "deterministic"]
        model = [row for row in assertions if row["grader"] == "model"]
        human = [row for row in assertions if row["grader"] == "human"]
        checks = (task_dir / "tests/activation/checks.py").read_text(encoding="utf-8")
        if f"DETERMINISTIC_ASSERTION_IDS = {tuple(row['id'] for row in deterministic)!r}" not in checks:
            raise ValueError(f"{task_dir}: deterministic assertion registration differs")
        judge_path = task_dir / "tests/semantic/judge.toml"
        if bool(model) != judge_path.is_file():
            raise ValueError(f"{task_dir}: semantic judge presence differs")
        if model:
            judge = tomllib.loads(judge_path.read_text(encoding="utf-8"))
            if [row["id"] for row in judge["criterion"]] != [row["id"] for row in model]:
                raise ValueError(f"{task_dir}: semantic assertion mapping differs")
        manual_path = task_dir / "tests/manual-review.yaml"
        if bool(human) != manual_path.is_file():
            raise ValueError(f"{task_dir}: manual-review presence differs")
        if human:
            manual = yaml.safe_load(manual_path.read_text(encoding="utf-8"))
            if [row["id"] for row in manual["assertions"]] != [row["id"] for row in human]:
                raise ValueError(f"{task_dir}: manual assertion mapping differs")
            if any(
                row.get("status") != "pending"
                or row.get("outcome") != "unknown"
                or row.get("evidence") != MANUAL_REVIEW_EVIDENCE
                for row in manual["assertions"]
            ):
                raise ValueError(f"{task_dir}: manual review must remain pending and unknown")
        research_snapshot = task_dir / "environment/.agents/skills/research"
        if tree_digest(research_snapshot) != tree_digest(REPO / "research"):
            raise ValueError(f"{task_dir}: research skill snapshot differs")
        for owner in ("article-writing", "diagnose", "docs-audit", "llm-wiki"):
            generated = task_dir / f"environment/.agents/skills/{owner}"
            source = REPO / f"evals/research/fixtures/owner-skills/{owner}"
            if tree_digest(generated) != tree_digest(source):
                raise ValueError(f"{task_dir}: {owner} fixture snapshot differs")


def main() -> int:
    args = parse_args()
    cases = load_cases()
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("canonical case ids must be unique")
    validate_deterministic_generation(cases)
    validate_tasks(args.tasks_dir, cases)
    counts = {
        grader: sum(
            assertion["grader"] == grader
            for case in cases
            for assertion in case["expected"]["assertions"]
        )
        for grader in ("deterministic", "model", "human")
    }
    print(f"validated {len(cases)} research tasks with grader counts {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
