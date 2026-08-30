"""Combine the deterministic Agent Skill structure checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import document
from .common import issue


def validate(root: Path, yaml: Any) -> dict[str, Any]:
    root = root.resolve()
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    try:
        frontmatter, body = document.parse_skill(root, yaml)
    except ValueError as exc:
        issue(errors, "frontmatter.invalid", str(exc))
    else:
        document.add_findings(root, frontmatter, body, errors)

    return {
        "status": "fail" if errors else "pass",
        "target": str(root),
        "errors": errors,
        "warnings": warnings,
        "summary": {"errors": len(errors), "warnings": len(warnings)},
    }
