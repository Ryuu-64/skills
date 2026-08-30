"""Read-only validation for one Agent Skill at any filesystem path."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from file_hashing import sha256_tree
from receipt_context import platform_receipt, target_receipt
from skill_validation import common, validator


def failure(target: Path, code: str, message: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "status": "fail",
        "mode": "validate",
        "target": {"path": str(target.absolute())},
        "platform": platform_receipt(),
        "errors": [{"code": code, "message": message}],
        "warnings": [],
        "behavior": {"status": "not_run"},
    }


def target_check_report(skill_path: Path) -> dict[str, Any]:
    try:
        target = skill_path.resolve()
    except (OSError, RuntimeError) as exc:
        return failure(skill_path, "target.path", str(exc))
    if not target.is_dir() or not (target / "SKILL.md").is_file():
        return failure(
            target,
            "target.skill_missing",
            f"target must be a directory containing SKILL.md: {target}",
        )

    try:
        before = sha256_tree(target)
        validation = validator.validate(target, common.yaml_module())
        after = sha256_tree(target)
    except (OSError, RuntimeError, UnicodeError, ValueError) as exc:
        return failure(target, "target.tool_error", str(exc))

    errors = list(validation["errors"])
    if before != after:
        errors.append(
            {
                "code": "target.modified",
                "message": "the target changed during read-only validation",
            }
        )
    return {
        "schema_version": 1,
        "status": "fail" if errors else "pass",
        "mode": "validate",
        "target": target_receipt(target, tree_sha256=after),
        "platform": platform_receipt(),
        "errors": errors,
        "warnings": validation["warnings"],
        "behavior": {
            "status": "not_run",
            "note": "structure validation is not behavior evidence",
        },
    }
