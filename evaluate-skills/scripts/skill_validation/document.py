"""Validate the normative Agent Skills ``SKILL.md`` contract."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .common import IDENTIFIER_RE, issue


FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
FRONTMATTER_RE = re.compile(
    r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL
)


def parse_skill(root: Path, yaml: Any) -> tuple[dict[str, Any], str]:
    path = root / "SKILL.md"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError("SKILL.md must begin with YAML frontmatter delimited by ---")
    try:
        frontmatter = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid SKILL.md YAML frontmatter: {exc}") from exc
    if not isinstance(frontmatter, dict):
        raise ValueError("SKILL.md YAML frontmatter must be a mapping")
    return frontmatter, text[match.end() :]


def add_findings(
    root: Path,
    frontmatter: dict[str, Any],
    body: str,
    errors: list[dict[str, str]],
) -> None:
    unknown = [
        key
        for key in frontmatter
        if not isinstance(key, str) or key not in FRONTMATTER_KEYS
    ]
    for key in sorted(unknown, key=str):
        issue(errors, "frontmatter.unknown_key", f"unknown frontmatter key: {key}")

    name = frontmatter.get("name")
    if not isinstance(name, str) or not IDENTIFIER_RE.fullmatch(name) or len(name) > 64:
        issue(
            errors,
            "name.format",
            "name must be 1-64 lowercase letters, digits, and single hyphens",
        )
    elif name != root.resolve().name:
        issue(
            errors,
            "name.directory_mismatch",
            f"name {name!r} must match directory {root.resolve().name!r}",
        )

    description = frontmatter.get("description")
    if not isinstance(description, str) or not description:
        issue(errors, "description.required", "description must be a non-empty string")
    elif len(description) > 1024:
        issue(
            errors, "description.length", "description must not exceed 1024 characters"
        )

    license_value = frontmatter.get("license")
    if license_value is not None and (
        not isinstance(license_value, str) or not license_value
    ):
        issue(errors, "license.type", "license must be a non-empty string")

    compatibility = frontmatter.get("compatibility")
    if compatibility is not None and (
        not isinstance(compatibility, str)
        or not compatibility
        or len(compatibility) > 500
    ):
        issue(
            errors,
            "compatibility.format",
            "compatibility must be a non-empty string of at most 500 characters",
        )

    metadata = frontmatter.get("metadata")
    if metadata is not None and (
        not isinstance(metadata, dict)
        or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in metadata.items()
        )
    ):
        issue(errors, "metadata.type", "metadata must map strings to strings")

    allowed_tools = frontmatter.get("allowed-tools")
    if allowed_tools is not None and not isinstance(allowed_tools, str):
        issue(errors, "allowed_tools.type", "allowed-tools must be a string")

    if not body.strip():
        issue(errors, "body.required", "SKILL.md must contain Markdown instructions")
