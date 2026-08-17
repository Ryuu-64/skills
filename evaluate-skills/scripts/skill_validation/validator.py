"""Combine Agent Skills structure and official-guide eval validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import document
from .common import issue
from .eval_contract import add_eval_findings


def validate(
    root: Path,
    yaml: Any,
    evals_path: Path | None = None,
    *,
    check_evals: bool = True,
) -> dict[str, Any]:
    root = root.resolve()
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    suite: dict[str, Any] | None = None
    try:
        frontmatter, body = document.parse_skill(root, yaml)
    except ValueError as exc:
        issue(errors, "frontmatter.invalid", str(exc))
        frontmatter = {}
    else:
        document.add_findings(root, frontmatter, body, errors)

    selected = (
        evals_path.resolve()
        if evals_path is not None
        else root / "evals" / "evals.json"
    )
    eval_errors_before = len(errors)
    if not check_evals:
        suite_status = "not_run"
    elif evals_path is not None and not selected.is_file():
        issue(errors, "evals.missing", f"evaluation file does not exist: {selected}")
        suite_status = "invalid"
    elif selected.is_file():
        name = frontmatter.get("name")
        if isinstance(name, str):
            suite = add_eval_findings(selected, root, name, errors)
        suite_status = (
            "valid"
            if suite is not None and len(errors) == eval_errors_before
            else "invalid"
        )
    else:
        suite_status = "not_found"

    return {
        "status": "fail" if errors else "pass",
        "target": str(root),
        "errors": errors,
        "warnings": warnings,
        "summary": {"errors": len(errors), "warnings": len(warnings)},
        "evals": {
            "path": str(selected) if check_evals and selected.is_file() else None,
            "status": suite_status,
            "case_count": len(suite.get("evals", [])) if suite else 0,
        },
    }
