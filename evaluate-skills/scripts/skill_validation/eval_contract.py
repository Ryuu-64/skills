"""Read the ``evals/evals.json`` format from the Agent Skills evaluation guide."""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from .common import issue


def load_evals(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"evals file must contain a JSON object: {path}")
    return value


def safe_input_file(skill_root: Path, value: str) -> Path | None:
    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)
    if (
        not value
        or "\\" in value
        or posix.is_absolute()
        or windows.is_absolute()
        or bool(windows.drive)
        or ".." in posix.parts
    ):
        return None
    path = (skill_root / Path(*posix.parts)).resolve()
    if not path.is_relative_to(skill_root.resolve()):
        return None
    return path


def add_eval_findings(
    path: Path,
    skill_root: Path,
    skill_name: str,
    errors: list[dict[str, str]],
) -> dict[str, Any] | None:
    try:
        suite = load_evals(path)
    except ValueError as exc:
        issue(errors, "evals.json", str(exc))
        return None

    if suite.get("skill_name") != skill_name:
        issue(
            errors,
            "evals.skill_name",
            f"skill_name must equal {skill_name!r}: {path}",
        )

    cases = suite.get("evals")
    if not isinstance(cases, list) or not cases:
        issue(errors, "evals.cases", f"evals must be a non-empty array: {path}")
        return suite

    seen_ids: set[str] = set()
    for index, case in enumerate(cases):
        label = f"{path}: evals[{index}]"
        if not isinstance(case, dict):
            issue(errors, "evals.case.type", f"case must be an object: {label}")
            continue

        case_id = case.get("id")
        valid_id = (isinstance(case_id, str) and bool(case_id.strip())) or (
            isinstance(case_id, int) and not isinstance(case_id, bool)
        )
        identity = str(case_id)
        if not valid_id or identity in seen_ids:
            issue(
                errors, "evals.case.id", f"id must be unique string or integer: {label}"
            )
        else:
            seen_ids.add(identity)

        for field in ("prompt", "expected_output"):
            value = case.get(field)
            if not isinstance(value, str) or not value.strip():
                issue(
                    errors,
                    f"evals.case.{field}",
                    f"{field} must be a non-empty string: {label}",
                )

        files = case.get("files", [])
        if not isinstance(files, list) or any(
            not isinstance(item, str) for item in files
        ):
            issue(
                errors, "evals.case.files", f"files must be an array of paths: {label}"
            )
        else:
            for relative in files:
                source = safe_input_file(skill_root, relative)
                if source is None:
                    issue(
                        errors,
                        "evals.case.file_path",
                        f"unsafe input path {relative!r}: {label}",
                    )
                elif not source.is_file() or source.is_symlink():
                    issue(
                        errors,
                        "evals.case.file_missing",
                        f"input file does not exist or is a symlink: {relative!r}: {label}",
                    )

        assertions = case.get("assertions", [])
        if not isinstance(assertions, list) or any(
            not isinstance(item, str) or not item.strip() for item in assertions
        ):
            issue(
                errors,
                "evals.case.assertions",
                f"assertions must be an array of non-empty strings: {label}",
            )
    return suite
