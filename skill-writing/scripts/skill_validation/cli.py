"""Command-line interface for skill validation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from runtime_contract import require_python_runtime

from .common import yaml_module
from .policy import load_policy
from .validator import validate


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_path", type=Path)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--eval-file", action="append", default=[], type=Path)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def report_for_tool_error(root: Path, code: str, message: str) -> dict[str, Any]:
    return {
        "status": "tool_error",
        "target": str(root.resolve()),
        "errors": [{"code": code, "message": message}],
        "warnings": [],
        "summary": {"errors": 1, "warnings": 0},
    }


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['target']}")
    for level in ("errors", "warnings"):
        for finding in report[level]:
            print(f"{level[:-1].upper()} [{finding['code']}] {finding['message']}")


def main() -> int:
    require_python_runtime()
    args = parse_args()
    try:
        yaml = yaml_module()
    except RuntimeError as exc:
        emit(report_for_tool_error(args.skill_path, "dependency.missing", str(exc)), args.json)
        return 2
    try:
        policy = load_policy(args.policy, yaml) if args.policy else None
    except ValueError as exc:
        emit(report_for_tool_error(args.skill_path, "policy.invalid", str(exc)), args.json)
        return 2
    result = validate(args.skill_path, yaml, policy, args.eval_file)
    emit(result, args.json)
    return 1 if result["errors"] else 0
