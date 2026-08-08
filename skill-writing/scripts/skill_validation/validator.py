#!/usr/bin/env python3
"""Validate an Agent Skill, repository policy, and portable eval case schema."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .common import IDENTIFIER_RE, issue, load_yaml, safe_relative_path
from .eval_contract import add_eval_findings
from . import document
from . import policy as repository_policy
def validate(
    root: Path,
    yaml: Any,
    policy: dict[str, Any] | None,
    eval_files: list[Path],
) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    try:
        frontmatter, body, skill_text = document.parse_skill(root, yaml)
    except ValueError as exc:
        issue(errors, "frontmatter.invalid", str(exc))
    else:
        document.add_frontmatter_findings(root, frontmatter, body, errors)
        document.add_integrity_findings(root, skill_text, errors, warnings)
        if policy is not None:
            repository_policy.add_findings(
                root, skill_text, frontmatter, policy, errors, document.direct_references
            )
        discovered = list((root / "evals").glob("*.yaml"))
        discovered += list((root / "evals").glob("*.yml"))
        skill_name = frontmatter.get("name")
        if not isinstance(skill_name, str):
            skill_name = root.resolve().name
        for eval_file in sorted(set(discovered + eval_files)):
            add_eval_findings(eval_file, yaml, skill_name, errors)
    return {
        "status": "fail" if errors else "pass",
        "target": str(root.resolve()),
        "errors": errors,
        "warnings": warnings,
        "summary": {"errors": len(errors), "warnings": len(warnings)},
    }
