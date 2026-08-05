#!/usr/bin/env python3
"""Validate canonical evals/<skill>/baselines/current.yaml records."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from baseline_contract import current_context, validate_baseline, yaml_module
from runtime_contract import require_python_runtime


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--all", action="store_true", help="validate every root skill")
    parser.add_argument("baseline", nargs="*", type=Path)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def add_error(errors: list[dict[str, str]], code: str, message: str, target: Path) -> None:
    errors.append({"code": code, "message": message, "target": str(target)})


def skill_names(repo_root: Path) -> list[str]:
    return sorted(
        path.parent.name
        for path in repo_root.glob("*/SKILL.md")
        if path.is_file()
    )


def validate_path(
    path: Path,
    *,
    repo_root: Path,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> None:
    try:
        baseline = yaml_module().safe_load(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        add_error(errors, "baseline.read", str(exc), path)
        return
    except Exception as exc:
        add_error(errors, "baseline.yaml", f"invalid YAML: {exc}", path)
        return
    skill_name = path.parent.parent.name
    try:
        context = current_context(repo_root, skill_name)
    except (OSError, ValueError, RuntimeError) as exc:
        add_error(errors, "baseline.context", str(exc), path)
        return
    for finding in validate_baseline(baseline, context=context):
        add_error(errors, finding["code"], finding["message"], path)
    if isinstance(baseline, dict) and baseline.get("acceptance") != "accepted":
        warnings.append(
            {
                "code": "baseline.not_accepted",
                "message": f"current baseline is {baseline.get('acceptance', 'invalid')}",
                "target": str(path),
            }
        )


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['summary']['baselines']} baselines")
    for level in ("errors", "warnings"):
        for finding in report[level]:
            print(
                f"{level[:-1].upper()} [{finding['code']}] "
                f"{finding['target']}: {finding['message']}"
            )


def main() -> int:
    require_python_runtime()
    args = parse_args()
    repo_root = args.repo_root.resolve()
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    paths = [path.resolve() for path in args.baseline]
    if args.all:
        for skill_name in skill_names(repo_root):
            path = repo_root / "evals" / skill_name / "baselines" / "current.yaml"
            if not path.is_file():
                add_error(
                    errors,
                    "baseline.current_missing",
                    f"missing canonical baseline for {skill_name}",
                    path,
                )
                continue
            paths.append(path)
    paths = sorted(set(paths))
    if not paths and not errors:
        add_error(
            errors,
            "baseline.none_selected",
            "pass --all or one or more baseline paths",
            repo_root,
        )
    for path in paths:
        validate_path(
            path,
            repo_root=repo_root,
            errors=errors,
            warnings=warnings,
        )
    report = {
        "status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "baselines": len(paths),
            "errors": len(errors),
            "warnings": len(warnings),
        },
    }
    emit(report, args.json)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
