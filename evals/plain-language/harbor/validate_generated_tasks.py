#!/usr/bin/env python3
"""Validate generated plain-language Harbor tasks."""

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
ADAPTER_SOURCE = REPO / "evals/plain-language/harbor/adapter/src"
if str(ADAPTER_SOURCE) not in sys.path:
    sys.path.insert(0, str(ADAPTER_SOURCE))

from plain_language_harbor_adapter.adapter import PlainLanguageAdapter  # noqa: E402


CASES = REPO / "evals/plain-language/cases.yaml"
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


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file()):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def validate_deterministic_generation(cases: list[dict[str, Any]]) -> None:
    with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
        PlainLanguageAdapter(CASES, Path(first)).run(overwrite=True)
        PlainLanguageAdapter(CASES, Path(second)).run(overwrite=True)
        if tree_digest(Path(first)) != tree_digest(Path(second)):
            raise ValueError("plain-language adapter output is not deterministic")
        if len(list(Path(first).iterdir())) != len(cases):
            raise ValueError("generated task count does not match canonical case count")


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
    validate_deterministic_generation(cases)
    validate_task_structure(args.tasks_dir, cases)
    print(f"validated {len(cases)} generated tasks: deterministic and Harbor-loadable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
