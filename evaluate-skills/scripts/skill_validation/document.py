"""SKILL.md parsing, frontmatter checks, and local-link integrity checks."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any
from urllib.parse import unquote, urlsplit

from .common import IDENTIFIER_RE, issue


FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
ALLOWED_EXTERNAL_SCHEMES = {"http", "https", "mailto"}
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
FRONTMATTER_RE = re.compile(
    r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)",
    re.DOTALL,
)
MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
ROOT_PATH_RE = re.compile(r"`((?:references|scripts|assets|evals)/[^`\s]+)`")


def parse_skill(root: Path, yaml: Any) -> tuple[dict[str, Any], str, str]:
    path = root / "SKILL.md"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError("SKILL.md must begin with YAML frontmatter delimited by ---")
    try:
        frontmatter = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML frontmatter: {exc}") from exc
    if not isinstance(frontmatter, dict):
        raise ValueError("YAML frontmatter must be a mapping")
    return frontmatter, text[match.end() :], text


def add_frontmatter_findings(
    root: Path,
    frontmatter: dict[str, Any],
    body: str,
    errors: list[dict[str, str]],
) -> None:
    for key in sorted(set(frontmatter) - FRONTMATTER_KEYS):
        issue(errors, "frontmatter.unknown_key", f"Unknown frontmatter key: {key}")

    name = frontmatter.get("name")
    if not isinstance(name, str) or not name:
        issue(errors, "name.required", "name must be a non-empty string")
    else:
        if len(name) > 64 or not IDENTIFIER_RE.fullmatch(name):
            issue(errors, "name.format", "name must be 1-64 characters of lowercase kebab-case")
        if name != root.resolve().name:
            issue(
                errors,
                "name.directory_mismatch",
                f"name {name!r} must match directory {root.resolve().name!r}",
            )

    description = frontmatter.get("description")
    if not isinstance(description, str) or not description:
        issue(errors, "description.required", "description must be a non-empty string")
    elif len(description) > 1024:
        issue(errors, "description.length", "description must not exceed 1024 characters")

    license_value = frontmatter.get("license")
    if license_value is not None and (
        not isinstance(license_value, str) or not license_value
    ):
        issue(errors, "license.type", "license must be a non-empty string")

    compatibility = frontmatter.get("compatibility")
    if compatibility is not None:
        if not isinstance(compatibility, str):
            issue(errors, "compatibility.type", "compatibility must be a string")
        elif not compatibility or len(compatibility) > 500:
            issue(
                errors,
                "compatibility.length",
                "compatibility must contain 1-500 characters",
            )

    metadata = frontmatter.get("metadata")
    if metadata is not None:
        if not isinstance(metadata, dict):
            issue(errors, "metadata.type", "metadata must be a mapping")
        elif any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in metadata.items()
        ):
            issue(errors, "metadata.value_type", "metadata keys and values must be strings")

    allowed_tools = frontmatter.get("allowed-tools")
    if allowed_tools is not None and not isinstance(allowed_tools, str):
        issue(errors, "allowed_tools.type", "allowed-tools must be a space-delimited string")
    if not body.strip():
        issue(errors, "body.required", "SKILL.md must contain a Markdown body")


def markdown_target(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and ">" in value:
        return value[1 : value.index(">")]
    return value.split(maxsplit=1)[0]


def local_target_error(target: str) -> tuple[str, str] | None:
    windows_path = PureWindowsPath(target)
    if windows_path.is_absolute() or windows_path.drive or WINDOWS_DRIVE_RE.match(target):
        return (
            "path.local_absolute",
            "uses a local absolute or drive-qualified path",
        )
    if PurePosixPath(target).is_absolute():
        return ("path.local_absolute", "uses a POSIX absolute path")

    parsed = urlsplit(target)
    if parsed.scheme:
        if parsed.scheme in ALLOWED_EXTERNAL_SCHEMES:
            return None
        if parsed.scheme == "file":
            return ("path.file_uri", "uses a local file URI")
        return (
            "path.unsupported_scheme",
            f"uses unsupported URI scheme {parsed.scheme!r}",
        )
    if parsed.netloc:
        return ("path.unsupported_netloc", "uses a scheme-relative URL or UNC-style authority")
    return None


def resolve_local(raw: str, source: Path, root: Path, root_relative: bool = False) -> Path | None:
    target = markdown_target(raw)
    if not target or target.startswith("#") or any(char in target for char in "*{}$<>"):
        return None
    if local_target_error(target) is not None:
        return None
    parsed = urlsplit(target)
    if parsed.scheme in ALLOWED_EXTERNAL_SCHEMES or not parsed.path:
        return None
    base = root if root_relative else source.parent
    return (base / unquote(parsed.path)).resolve()


def direct_references(root: Path, skill_text: str) -> set[str]:
    skill_file = root / "SKILL.md"
    candidates = [(match.group(1), False) for match in MARKDOWN_LINK_RE.finditer(skill_text)]
    candidates += [(match.group(1), True) for match in ROOT_PATH_RE.finditer(skill_text)]
    found: set[str] = set()
    for raw, root_relative in candidates:
        target = resolve_local(raw, skill_file, root, root_relative)
        if target is None:
            continue
        try:
            relative = target.relative_to(root.resolve())
        except ValueError:
            continue
        if relative.parts[:1] == ("references",):
            found.add(relative.as_posix())
    return found


def add_integrity_findings(
    root: Path,
    skill_text: str,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> None:
    root = root.resolve()
    direct = direct_references(root, skill_text)
    for source in sorted(root.rglob("*.md")):
        if set(source.relative_to(root).parts[:-1]) & {
            ".git",
            "__pycache__",
            "artifacts",
            "baselines",
            "tests",
        }:
            continue
        try:
            text = source.read_text(encoding="utf-8-sig")
        except OSError as exc:
            issue(errors, "integrity.read_error", f"Cannot read {source}: {exc}")
            continue
        targets = [(match.group(1), False) for match in MARKDOWN_LINK_RE.finditer(text)]
        targets += [(match.group(1), True) for match in ROOT_PATH_RE.finditer(text)]
        for raw, root_relative in targets:
            target_text = markdown_target(raw)
            if target_text:
                local_error = local_target_error(target_text)
                if local_error is not None:
                    code, message = local_error
                    issue(
                        errors,
                        code,
                        f"{source.relative_to(root)} {message}: {raw}",
                    )
                    continue
            target = resolve_local(raw, source, root, root_relative)
            if target is None:
                continue
            try:
                relative = target.relative_to(root)
            except ValueError:
                issue(
                    errors,
                    "path.outside_skill",
                    f"{source.relative_to(root)} points outside the skill: {raw}",
                )
                continue
            if not target.exists():
                issue(
                    errors,
                    "path.missing",
                    f"{source.relative_to(root)} points to missing path: {relative}",
                )
            if (
                source != root / "SKILL.md"
                and "references" in source.relative_to(root).parts[:-1]
                and relative.parts[:1] == ("references",)
                and relative.as_posix() not in direct
            ):
                issue(
                    warnings,
                    "reference.deep_chain",
                    f"{source.relative_to(root)} links to {relative}; link it from SKILL.md",
                )

    references = root / "references"
    if references.is_dir():
        for path in sorted(references.rglob("*")):
            relative = path.relative_to(root).as_posix()
            if path.is_file() and relative not in direct:
                issue(
                    warnings,
                    "reference.unreferenced",
                    f"{relative} is not referenced directly from SKILL.md",
                )
    if len(skill_text.splitlines()) > 500:
        issue(warnings, "skill.too_long", "SKILL.md exceeds 500 lines")
