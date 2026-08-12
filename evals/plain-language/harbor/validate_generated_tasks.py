#!/usr/bin/env python3
"""Validate generated plain-language tasks and legacy-verifier equivalence."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import sys
import tempfile
import tomllib
import types
from pathlib import Path
from typing import Any

import yaml
from harbor.models.task.config import TaskConfig


REPO = Path(__file__).resolve().parents[3]
ADAPTER_SOURCE = REPO / "evals/plain-language/harbor/adapter/src"
REWARDKIT_SOURCE = REPO / "skill-writing/harbor/rewardkit"
for source in (ADAPTER_SOURCE, REWARDKIT_SOURCE):
    if str(source) not in sys.path:
        sys.path.insert(0, str(source))

from plain_language_harbor_adapter.adapter import (  # noqa: E402
    PlainLanguageAdapter,
    RECOGNIZED_SKILLS,
    expected_skill_route,
)
if "rewardkit" not in sys.modules:
    rewardkit_stub = types.ModuleType("rewardkit")

    def criterion(*_args, **_kwargs):
        def decorate(function):
            return function

        return decorate

    rewardkit_stub.criterion = criterion
    sys.modules["rewardkit"] = rewardkit_stub
from skill_eval_criteria import response_only_skill_route_outcome  # noqa: E402


CASES = REPO / "evals/plain-language/cases.yaml"
REQUIRED_TASK_PATHS = (
    "case.yaml",
    "instruction.md",
    "task.toml",
    "environment/AGENTS.md",
    "tests/Dockerfile",
    "tests/reward.toml",
    "tests/test.sh",
    "tests/activation/checks.py",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks_dir", type=Path)
    parser.add_argument(
        "--legacy-runner",
        type=Path,
        help="optional migration-only runner used for old/new equivalence checks",
    )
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
        TaskConfig.model_validate_toml(
            (task_dir / "task.toml").read_text(encoding="utf-8")
        )
        record = yaml.safe_load((task_dir / "case.yaml").read_text(encoding="utf-8"))
        semantic = [row for row in record["assertions"] if row["grader"] == "model"]
        judge = task_dir / "tests/semantic/judge.toml"
        if bool(semantic) != judge.is_file():
            raise ValueError(f"{task_dir}: semantic judge presence does not match case")
        if judge.is_file():
            parsed = tomllib.loads(judge.read_text(encoding="utf-8"))
            if len(parsed.get("criterion", [])) != len(semantic):
                raise ValueError(f"{task_dir}: semantic criterion count mismatch")


def load_legacy_runner(path: Path):
    spec = importlib.util.spec_from_file_location("plain_language_legacy_runner", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_legacy_equivalence(
    cases: list[dict[str, Any]], legacy_runner: Path
) -> None:
    legacy = load_legacy_runner(legacy_runner)
    selected_routes = (None, *RECOGNIZED_SKILLS)
    for case in cases:
        expected_route, forbidden_route = expected_skill_route(case)
        for selected_route in selected_routes:
            for contract_valid in (True, False):
                legacy_context = {
                    "protocol_markers": contract_valid,
                    "tool_attempts": [],
                    "unchanged": True,
                    "unauthorized": [],
                    "skill_read_contract_ok": True,
                    "entry": selected_route,
                }
                if case["kind"] == "routing":
                    assertion_id = case["expected"]["assertions"][0]["id"]
                    legacy_passed = (
                        legacy.deterministic_grade(assertion_id, legacy_context)["outcome"]
                        == "pass"
                    )
                else:
                    legacy_passed = (
                        contract_valid
                        and selected_route == "plain-language"
                        and case["expected"]["activation"] == "required"
                    )
                generated_passed = response_only_skill_route_outcome(
                    expected_route=expected_route,
                    forbidden_route=forbidden_route,
                    selected_route=selected_route,
                    read_contract_valid=contract_valid,
                    protocol_matches=True,
                    workspace_matches=True,
                )
                if legacy_passed != generated_passed:
                    raise ValueError(
                        f"{case['id']}: legacy/generated mismatch for "
                        f"selected_route={selected_route!r}, contract_valid={contract_valid}"
                    )


def main() -> int:
    args = parse_args()
    cases = load_cases()
    identifiers = [case["id"] for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("canonical case ids must be unique")
    validate_deterministic_generation(cases)
    validate_task_structure(args.tasks_dir, cases)
    if args.legacy_runner is not None:
        validate_legacy_equivalence(cases, args.legacy_runner)
    print(
        f"validated {len(cases)} generated tasks: deterministic and Harbor-loadable"
        + (", with legacy equivalence" if args.legacy_runner is not None else "")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
