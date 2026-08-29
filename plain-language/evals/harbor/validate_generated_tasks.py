#!/usr/bin/env python3
"""Validate generated plain-language Harbor tasks."""

from __future__ import annotations

import argparse
import tomllib
from pathlib import Path
from typing import Any

import yaml
from harbor.models.task.task import Task


REPO = Path(__file__).resolve().parents[3]
CASES = REPO / "plain-language/evals/cases.yaml"
REQUIRED_TASK_PATHS = (
    "case.yaml",
    "environment/AGENTS.md",
    "tests/Dockerfile",
    "tests/reward.toml",
    "tests/activation/checks.py",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks_dir", type=Path)
    return parser.parse_args()


def load_cases() -> list[dict[str, Any]]:
    suite = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    return suite["cases"]


def validate_task_structure(tasks_dir: Path, cases: list[dict[str, Any]]) -> None:
    task_dirs = sorted(path for path in tasks_dir.iterdir() if path.is_dir())
    case_ids = [case["id"] for case in cases]
    if [path.name for path in task_dirs] != sorted(case_ids):
        raise ValueError("generated task directories do not match canonical case ids")
    for task_dir in task_dirs:
        missing = [name for name in REQUIRED_TASK_PATHS if not (task_dir / name).is_file()]
        if missing:
            raise ValueError(f"{task_dir}: missing required files: {missing}")
        if not Task.is_valid_dir(task_dir):
            raise ValueError(f"{task_dir}: Harbor task is invalid")
        record = yaml.safe_load((task_dir / "case.yaml").read_text(encoding="utf-8"))
        semantic = [row for row in record["assertions"] if row["grader"] == "model"]
        judge = task_dir / "tests/semantic/judge.toml"
        if bool(semantic) != judge.is_file():
            raise ValueError(f"{task_dir}: semantic judge presence does not match case")
        if judge.is_file():
            parsed = tomllib.loads(judge.read_text(encoding="utf-8"))
            if len(parsed.get("criterion", [])) != len(semantic):
                raise ValueError(f"{task_dir}: semantic criterion count mismatch")


def main() -> int:
    args = parse_args()
    cases = load_cases()
    identifiers = [case["id"] for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("canonical case ids must be unique")
    validate_task_structure(args.tasks_dir, cases)
    print(f"validated {len(cases)} generated tasks: Harbor-loadable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
