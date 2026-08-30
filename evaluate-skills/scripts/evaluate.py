#!/usr/bin/env python3
"""Validate one Agent Skill from any filesystem location."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

from runtime_contract import require_python_runtime

require_python_runtime()

from target_checks import target_check_report  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)

    validate = subparsers.add_parser("validate", help="validate Agent Skill structure")
    validate.add_argument("--skill-path", type=Path, required=True)
    validate.add_argument("--json", action="store_true")
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(argv)


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['mode']}")
    print(f"target: {report['target']['path']}")
    for finding in report.get("errors", []):
        print(f"  [{finding['code']}] {finding['message']}")


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    report = target_check_report(args.skill_path)
    emit(report, args.json)
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
