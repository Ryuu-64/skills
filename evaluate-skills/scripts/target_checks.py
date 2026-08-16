"""Run read-only checks for one Agent Skill at an arbitrary filesystem path."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from baseline_contract import sha256_tree
from receipt_context import platform_receipt, suite_receipt, target_receipt
from skill_validation import common as validation_common
from skill_validation import policy as validation_policy
from skill_validation import validator


def target_check_report(
    skill_path: Path,
    *,
    policy_path: Path | None = None,
    suite_paths: Sequence[Path] = (),
) -> dict[str, Any]:
    target = skill_path.resolve()
    if not target.is_dir() or not (target / "SKILL.md").is_file():
        return {
            "schema_version": 1,
            "status": "fail",
            "mode": "validate",
            "target": {"path": str(target)},
            "platform": platform_receipt(),
            "errors": [
                {
                    "code": "target.skill_missing",
                    "message": f"target must be a directory containing SKILL.md: {target}",
                }
            ],
            "warnings": [],
            "behavior": {"status": "not_run"},
            "next_action": "provide the exact Agent Skill directory",
        }

    try:
        yaml = validation_common.yaml_module()
        policy = (
            validation_policy.load_policy(policy_path.resolve(), yaml)
            if policy_path is not None
            else None
        )
        suites = [path.resolve() for path in suite_paths]
        suite_before = [suite_receipt(path) for path in suites]
        before = sha256_tree(target)
        validation = validator.validate(
            target,
            yaml,
            policy,
            suites,
        )
        after = sha256_tree(target)
        suite_after = [suite_receipt(path) for path in suites]
    except (OSError, RuntimeError, ValueError) as exc:
        return {
            "schema_version": 1,
            "status": "fail",
            "mode": "validate",
            "target": {"path": str(target)},
            "platform": platform_receipt(),
            "errors": [{"code": "target.tool_error", "message": str(exc)}],
            "warnings": [],
            "behavior": {"status": "not_run"},
            "next_action": "fix the reported tool or input error",
        }

    errors = list(validation["errors"])
    if before != after:
        errors.append(
            {
                "code": "target.modified",
                "message": "the target package changed during read-only validation",
            }
        )
    if suite_before != suite_after:
        errors.append(
            {
                "code": "suite.modified",
                "message": "an evaluation suite changed during read-only validation",
            }
        )
    status = "fail" if errors else "pass"
    return {
        "schema_version": 1,
        "status": status,
        "mode": "validate",
        "target": target_receipt(target),
        "suites": suite_after,
        "platform": platform_receipt(),
        "errors": errors,
        "warnings": validation["warnings"],
        "behavior": {
            "status": "not_run",
            "note": "structure validation is not behavior evidence",
        },
        "next_action": (
            "review warnings and select an explicit behavior suite if needed"
            if status == "pass"
            else "fix the reported target validation errors"
        ),
    }
