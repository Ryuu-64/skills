#!/usr/bin/env python3
"""Hard lint for llm-wiki during its staged OKF v0.2 migration."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote

import yaml
from yaml.constructor import ConstructorError


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


WIKI_REQUIRED = ("title", "aliases", "tags", "status", "created", "updated")
SOURCE_REQUIRED = (
    "title",
    "source_type",
    "source_url",
    "status",
    "created",
    "reviewed",
    "tags",
)
OKF_REQUIRED = ("type", "title", "description")
OKF_STATUS = {"draft", "stable", "deprecated"}
RESERVED_MARKDOWN = {"index.md", "log.md"}
MIGRATION_CODE = "OKF_MIGRATION_PENDING"


class UniqueKeyLoader(yaml.BaseLoader):
    """Load YAML as strings/collections and reject duplicate mapping keys."""


def _construct_unique_mapping(
    loader: UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "found an unhashable key",
                key_node.start_mark,
            ) from exc
        if duplicate:
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)


@dataclass(frozen=True)
class Options:
    json_output: bool = False
    markdown: bool = False
    out: str | None = None
    changed: bool = False


@dataclass
class Frontmatter:
    values: dict[str, Any] | None
    error: str | None = None
    error_line: int | None = None


@dataclass
class Note:
    absolute_path: Path
    relative_path: str
    relative_no_ext: str
    basename: str
    frontmatter: Frontmatter | None


def parse_args(arguments: list[str]) -> Options:
    json_output = False
    markdown = False
    out: str | None = None
    changed = False
    index = 0
    while index < len(arguments):
        argument = arguments[index]
        if argument == "--json":
            json_output = True
        elif argument == "--markdown":
            markdown = True
        elif argument == "--out":
            index += 1
            if index >= len(arguments):
                raise ValueError("--out requires a path")
            out = arguments[index]
        elif argument == "--changed":
            changed = True
        elif argument in {"--hard", "--all"}:
            pass
        else:
            raise ValueError(f"Unsupported option: {argument}")
        index += 1
    return Options(json_output=json_output, markdown=markdown, out=out, changed=changed)


def resolve_root() -> Path:
    root = Path(os.environ.get("LLM_WIKI_ROOT", os.getcwd())).resolve()
    markers = ("AGENTS.md", "index.md", "logs", "wiki", "sources")
    missing = [marker for marker in markers if not (root / marker).exists()]
    if missing:
        raise ValueError(f"LLM_WIKI_ROOT marker missing in {root}: {', '.join(missing)}")
    return root


def to_posix(path: Path) -> str:
    return path.as_posix()


def relative(root: Path, path: Path) -> str:
    return to_posix(path.relative_to(root))


def walk_markdown(root: Path) -> list[Path]:
    result: list[Path] = []
    for directory, directories, filenames in os.walk(root):
        directories[:] = sorted(item for item in directories if item != ".git")
        for filename in sorted(filenames):
            if filename.lower().endswith(".md"):
                result.append(Path(directory) / filename)
    return sorted(result)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def parse_frontmatter(text: str) -> Frontmatter | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        return Frontmatter(values=None, error="frontmatter closing delimiter is missing", error_line=1)
    raw = "\n".join(lines[1:end])
    try:
        loaded = yaml.load(raw, Loader=UniqueKeyLoader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        line = mark.line + 2 if mark is not None else 1
        problem = getattr(exc, "problem", None) or str(exc).splitlines()[0]
        return Frontmatter(values=None, error=problem, error_line=line)
    if loaded is None:
        return Frontmatter(values={})
    if not isinstance(loaded, dict):
        return Frontmatter(values=None, error="frontmatter root must be a mapping", error_line=2)
    if not all(isinstance(key, str) for key in loaded):
        return Frontmatter(values=None, error="frontmatter keys must be strings", error_line=2)
    return Frontmatter(values=loaded)


def build_notes(root: Path) -> tuple[list[Note], list[Note]]:
    all_notes: list[Note] = []
    identity_notes: list[Note] = []
    for absolute_path in walk_markdown(root):
        relative_path = relative(root, absolute_path)
        note = Note(
            absolute_path=absolute_path,
            relative_path=relative_path,
            relative_no_ext=re.sub(r"\.md$", "", relative_path, flags=re.IGNORECASE),
            basename=absolute_path.stem,
            frontmatter=parse_frontmatter(read_text(absolute_path)),
        )
        all_notes.append(note)
        if relative_path.startswith(("wiki/", "sources/")):
            identity_notes.append(note)
    return all_notes, identity_notes


def issue(
    code: str,
    severity: str,
    file: str,
    message: str,
    *,
    line: int | None = None,
    column: int | None = None,
    target: str | None = None,
    suggestion: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "layer": "hard",
        "autofixable": False,
        "code": code,
        "severity": severity,
        "file": file,
        "message": message,
    }
    for key, value in (
        ("line", line),
        ("column", column),
        ("target", target),
        ("suggestion", suggestion),
    ):
        if value is not None:
            result[key] = value
    return result


def is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in {"", "null", "~"}
    if isinstance(value, (list, dict)):
        return len(value) == 0
    return False


def nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and not is_empty(value)


def is_iso_date(value: Any, *, datetime_required: bool = False) -> bool:
    if not isinstance(value, str) or is_empty(value):
        return False
    candidate = value.strip()
    try:
        if datetime_required:
            if "T" not in candidate:
                return False
            datetime.fromisoformat(candidate.replace("Z", "+00:00"))
        elif "T" in candidate:
            datetime.fromisoformat(candidate.replace("Z", "+00:00"))
        else:
            date.fromisoformat(candidate)
    except ValueError:
        return False
    return True


def actor_is_valid(value: Any) -> bool:
    if not nonempty_string(value):
        return False
    actor = value.strip()
    if re.fullmatch(r"(?:human|process):[^\s:]+", actor):
        return True
    return re.fullmatch(r"[^\s/:]+/[^\s/]+", actor) is not None


def is_reserved(note: Note) -> bool:
    return note.absolute_path.name.lower() in RESERVED_MARKDOWN


def migrated_values(note: Note) -> dict[str, Any] | None:
    values = note.frontmatter.values if note.frontmatter and note.frontmatter.values is not None else None
    if values is None:
        return None
    value = values.get("type")
    return values if nonempty_string(value) else None


def lint_parse_errors(notes: Iterable[Note]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for note in notes:
        if is_reserved(note) or note.frontmatter is None or note.frontmatter.error is None:
            continue
        issues.append(
            issue(
                "FRONTMATTER_INVALID_YAML",
                "error",
                note.relative_path,
                f"Frontmatter is not valid unambiguous YAML: {note.frontmatter.error}.",
                line=note.frontmatter.error_line,
                suggestion="Fix the YAML syntax or duplicate key before relying on its metadata.",
            )
        )
    return issues


def lint_legacy(note: Note) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    is_wiki = note.relative_path.startswith("wiki/")
    is_source = note.relative_path.startswith("sources/")
    if not (is_wiki or is_source):
        return issues
    if note.frontmatter is None:
        issues.append(
            issue(
                "FRONTMATTER_MISSING",
                "error",
                note.relative_path,
                "Markdown file is missing frontmatter.",
                suggestion=f"Add required {'wiki' if is_wiki else 'source'} frontmatter.",
            )
        )
        return issues
    if note.frontmatter.values is None:
        return issues
    values = note.frontmatter.values
    required = WIKI_REQUIRED if is_wiki else SOURCE_REQUIRED
    for key in required:
        if key not in values:
            issues.append(
                issue(
                    "FRONTMATTER_FIELD_MISSING",
                    "error",
                    note.relative_path,
                    f"Frontmatter missing required field: {key}.",
                    target=key,
                    suggestion=f"Add {key} to frontmatter.",
                )
            )
    date_fields = ("created", "updated") if is_wiki else ("created", "reviewed")
    for key in date_fields:
        if key in values and not is_empty(values[key]) and not is_iso_date(values[key]):
            issues.append(
                issue(
                    "FRONTMATTER_INVALID_DATE",
                    "warning",
                    note.relative_path,
                    f"Frontmatter date field is not a plain ISO date/datetime: {key}.",
                    target=key,
                    suggestion="Prefer yyyy-mm-dd; legacy date issues remain warnings.",
                )
            )
    return issues


def lint_event(
    note: Note, field: str, value: Any, *, allow_bare_mapping: bool
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    events: list[Any]
    if allow_bare_mapping and isinstance(value, dict):
        events = [value]
    elif isinstance(value, list):
        events = value
    elif field == "generated" and isinstance(value, dict):
        events = [value]
    else:
        expected = "a mapping or list of mappings" if allow_bare_mapping else "a mapping"
        return [
            issue(
                "OKF_FIELD_INVALID_TYPE",
                "error",
                note.relative_path,
                f"OKF field {field} must be {expected}.",
                target=field,
            )
        ]
    if not events:
        return [
            issue(
                "OKF_FIELD_EMPTY",
                "error",
                note.relative_path,
                f"Optional OKF field {field} must not be empty when present.",
                target=field,
            )
        ]
    for index, event in enumerate(events):
        target = field if len(events) == 1 else f"{field}[{index}]"
        if not isinstance(event, dict):
            issues.append(
                issue(
                    "OKF_EVENT_INVALID_TYPE",
                    "error",
                    note.relative_path,
                    f"{target} must be a mapping with by and at.",
                    target=target,
                )
            )
            continue
        for required in ("by", "at"):
            if required not in event or is_empty(event[required]):
                issues.append(
                    issue(
                        "OKF_EVENT_FIELD_MISSING",
                        "error",
                        note.relative_path,
                        f"{target} is missing nonempty {required}.",
                        target=f"{target}.{required}",
                    )
                )
        if "by" in event and not is_empty(event["by"]) and not actor_is_valid(event["by"]):
            issues.append(
                issue(
                    "OKF_ACTOR_INVALID",
                    "error",
                    note.relative_path,
                    f"{target}.by must use human:<id>, process:<id>, or <producer>/<version>.",
                    target=f"{target}.by",
                )
            )
        if "at" in event and not is_empty(event["at"]) and not is_iso_date(
            event["at"], datetime_required=True
        ):
            issues.append(
                issue(
                    "OKF_EVENT_TIME_INVALID",
                    "error",
                    note.relative_path,
                    f"{target}.at must be an ISO 8601 datetime.",
                    target=f"{target}.at",
                )
            )
    return issues


def lint_okf(note: Note, values: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for key in OKF_REQUIRED:
        if key not in values or not nonempty_string(values[key]):
            issues.append(
                issue(
                    "OKF_REQUIRED_FIELD_INVALID",
                    "error",
                    note.relative_path,
                    f"Migrated page requires a nonempty string field: {key}.",
                    target=key,
                )
            )
    for key in ("id", "resource"):
        if key in values and not nonempty_string(values[key]):
            issues.append(
                issue(
                    "OKF_FIELD_INVALID_TYPE",
                    "error",
                    note.relative_path,
                    f"Optional OKF field {key} must be a nonempty string when present.",
                    target=key,
                )
            )
    if "tags" in values:
        tags = values["tags"]
        if not isinstance(tags, list) or not tags or not all(nonempty_string(tag) for tag in tags):
            issues.append(
                issue(
                    "OKF_TAGS_INVALID",
                    "error",
                    note.relative_path,
                    "Optional OKF tags must be a nonempty list of nonempty strings.",
                    target="tags",
                )
            )
    if "status" in values:
        status = values["status"]
        if not nonempty_string(status) or status not in OKF_STATUS:
            issues.append(
                issue(
                    "OKF_STATUS_INVALID",
                    "error",
                    note.relative_path,
                    "OKF status must be draft, stable, or deprecated; absent means stable.",
                    target="status",
                )
            )
    if "sources" in values:
        sources = values["sources"]
        if not isinstance(sources, list) or not sources:
            issues.append(
                issue(
                    "OKF_SOURCES_INVALID",
                    "error",
                    note.relative_path,
                    "Optional OKF sources must be a nonempty list.",
                    target="sources",
                )
            )
        else:
            for index, source in enumerate(sources):
                target = f"sources[{index}]"
                if not isinstance(source, dict):
                    issues.append(
                        issue(
                            "OKF_SOURCE_INVALID_TYPE",
                            "error",
                            note.relative_path,
                            f"{target} must be a mapping.",
                            target=target,
                        )
                    )
                    continue
                if "resource" not in source or not nonempty_string(source["resource"]):
                    issues.append(
                        issue(
                            "OKF_SOURCE_RESOURCE_INVALID",
                            "error",
                            note.relative_path,
                            f"{target} requires a nonempty resource string.",
                            target=f"{target}.resource",
                        )
                    )
                for optional in ("id", "title"):
                    if optional in source and not nonempty_string(source[optional]):
                        issues.append(
                            issue(
                                "OKF_SOURCE_FIELD_INVALID",
                                "error",
                                note.relative_path,
                                f"{target}.{optional} must be a nonempty string when present.",
                                target=f"{target}.{optional}",
                            )
                        )
    if "generated" in values:
        issues.extend(lint_event(note, "generated", values["generated"], allow_bare_mapping=False))
    if "verified" in values:
        issues.extend(lint_event(note, "verified", values["verified"], allow_bare_mapping=True))
    return issues


def git_new_or_renamed(root: Path) -> set[str]:
    paths: set[str] = set()
    commands = (
        ("diff", "--name-status", "--find-renames", "--diff-filter=AR"),
        ("diff", "--cached", "--name-status", "--find-renames", "--diff-filter=AR"),
    )
    for command in commands:
        result = subprocess.run(
            ("git", "-c", "core.quotepath=false", *command),
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        for line in result.stdout.splitlines():
            fields = line.split("\t")
            if not fields:
                continue
            status = fields[0]
            if status.startswith("A") and len(fields) >= 2:
                paths.add(fields[1].replace("\\", "/"))
            elif status.startswith("R") and len(fields) >= 3:
                paths.add(fields[2].replace("\\", "/"))
    untracked = subprocess.run(
        ("git", "-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    paths.update(line.replace("\\", "/") for line in untracked.stdout.splitlines() if line)
    return paths


def lint_frontmatter(notes: Iterable[Note], changed_paths: set[str]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for note in notes:
        if is_reserved(note):
            continue
        values = migrated_values(note)
        if values is not None:
            issues.extend(lint_okf(note, values))
            continue
        raw_values = note.frontmatter.values if note.frontmatter and note.frontmatter.values else {}
        if "type" in raw_values and not nonempty_string(raw_values["type"]):
            issues.append(
                issue(
                    "OKF_TYPE_INVALID",
                    "error",
                    note.relative_path,
                    "OKF type must be a nonempty descriptive string.",
                    target="type",
                )
            )
        is_new = note.relative_path in changed_paths
        issues.append(
            issue(
                MIGRATION_CODE,
                "error" if is_new else "warning",
                note.relative_path,
                "Page has not yet migrated to the local OKF frontmatter contract.",
                target="type",
                suggestion=(
                    "New or renamed pages must add type, title, and description."
                    if is_new
                    else "Migrate this legacy page in a planned batch; ordinary edits are not blocked."
                ),
            )
        )
        issues.extend(lint_legacy(note))
    return issues


def add_identity(identity: dict[str, set[str]], key: str, relative_path: str) -> None:
    normalized = re.sub(r"\.md$", "", key.strip(), flags=re.IGNORECASE).lower()
    if normalized:
        identity.setdefault(normalized, set()).add(relative_path)


def as_array(value: Any) -> list[str]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str) and item.strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def build_identity(notes: Iterable[Note]) -> dict[str, set[str]]:
    identity: dict[str, set[str]] = {}
    for note in notes:
        add_identity(identity, note.basename, note.relative_path)
        add_identity(identity, note.relative_no_ext, note.relative_path)
    return identity


def lint_identity(identity: dict[str, set[str]]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for key, paths in identity.items():
        if len(paths) <= 1:
            continue
        files = sorted(paths)
        issues.append(
            issue(
                "NOTE_IDENTITY_COLLISION",
                "error",
                files[0],
                f"Note identity resolves to multiple files: {', '.join(files)}.",
                target=key,
                suggestion="Rename a file, title, or alias so wikilink resolution is deterministic.",
            )
        )
    return issues


def lint_identity_hints(
    notes: Iterable[Note], base_identity: dict[str, set[str]]
) -> list[dict[str, Any]]:
    hints: dict[str, set[str]] = {}
    for note in notes:
        values = note.frontmatter.values if note.frontmatter and note.frontmatter.values else {}
        title = values.get("title")
        if isinstance(title, str):
            add_identity(hints, title, note.relative_path)
        for alias in as_array(values.get("aliases")):
            add_identity(hints, alias, note.relative_path)
    issues: list[dict[str, Any]] = []
    for key, paths in hints.items():
        if len(paths) <= 1:
            continue
        base_paths = base_identity.get(key)
        if base_paths and len(base_paths) == 1:
            continue
        files = sorted(paths)
        issues.append(
            issue(
                "NOTE_IDENTITY_HINT_COLLISION",
                "warning",
                files[0],
                f"Title or alias identity is shared by multiple files: {', '.join(files)}.",
                target=key,
                suggestion="Consider making titles or aliases unique before enabling alias-based hard resolution.",
            )
        )
    return issues


def strip_fenced_code(text: str) -> str:
    def preserve_newlines(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    text = re.sub(r"```[\s\S]*?```", preserve_newlines, text)
    return re.sub(r"`[^`\n]*`", lambda match: " " * len(match.group(0)), text)


def line_column(text: str, index: int) -> tuple[int, int]:
    before = text[:index]
    line = before.count("\n") + 1
    last_newline = before.rfind("\n")
    return line, index + 1 if last_newline < 0 else index - last_newline


def resolve_wikilink(identity: dict[str, set[str]], target: str) -> set[str] | None:
    normalized = re.sub(r"\.md$", "", target.strip(), flags=re.IGNORECASE).lower()
    return identity.get(normalized)


def lint_wikilinks(root: Path, identity: dict[str, set[str]]) -> list[dict[str, Any]]:
    files = [root / "index.md", *walk_markdown(root / "wiki"), *walk_markdown(root / "sources")]
    issues: list[dict[str, Any]] = []
    pattern = re.compile(r"(?<!!)\[\[([^\]]+)\]\]")
    for path in files:
        if not path.exists():
            continue
        rel_path = relative(root, path)
        scan_text = strip_fenced_code(read_text(path))
        for match in pattern.finditer(scan_text):
            if match.start() > 0 and scan_text[match.start() - 1] == "\\":
                continue
            target = match.group(1).split("|", 1)[0].split("#", 1)[0].strip()
            if not target:
                continue
            resolved = resolve_wikilink(identity, target)
            line, column = line_column(scan_text, match.start())
            if not resolved:
                issues.append(
                    issue(
                        "WIKI_LINK_MISSING",
                        "error",
                        rel_path,
                        "Wikilink target does not resolve to wiki/ or sources/.",
                        line=line,
                        column=column,
                        target=target,
                        suggestion="Create the target page, update the link, or add a valid alias.",
                    )
                )
            elif len(resolved) > 1:
                issues.append(
                    issue(
                        "WIKI_LINK_AMBIGUOUS",
                        "error",
                        rel_path,
                        f"Wikilink target resolves to multiple files: {', '.join(sorted(resolved))}.",
                        line=line,
                        column=column,
                        target=target,
                        suggestion="Use a path-qualified wikilink or remove the identity collision.",
                    )
                )
    return issues


def lint_markdown_relative_links(root: Path) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    pattern = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
    for path in walk_markdown(root):
        rel_path = relative(root, path)
        scan_text = strip_fenced_code(read_text(path))
        for match in pattern.finditer(scan_text):
            href = match.group(1).strip().split()[0].strip("<>")
            if not href or re.match(r"^(https?:|mailto:|app:|file:|obsidian:|#)", href, re.IGNORECASE):
                continue
            path_part = href.split("#", 1)[0]
            if not path_part:
                continue
            target = (path.parent / unquote(path_part)).resolve()
            if not target.exists():
                line, column = line_column(scan_text, match.start())
                issues.append(
                    issue(
                        "MARKDOWN_RELATIVE_LINK_MISSING",
                        "error",
                        rel_path,
                        "Markdown relative link target does not exist.",
                        line=line,
                        column=column,
                        target=href,
                        suggestion="Fix the relative path or create the target file.",
                    )
                )
    return issues


def lint_navigation_targets(root: Path, identity: dict[str, set[str]]) -> list[dict[str, Any]]:
    files = (root / "index.md", root / "wiki" / "知识库" / "来源管理" / "来源目录.md")
    issues: list[dict[str, Any]] = []
    pattern = re.compile(r"(?<!!)\[\[([^\]]+)\]\]")
    for path in files:
        if not path.exists():
            continue
        rel_path = relative(root, path)
        scan_text = strip_fenced_code(read_text(path))
        for match in pattern.finditer(scan_text):
            target = match.group(1).split("|", 1)[0].split("#", 1)[0].strip()
            if target and not resolve_wikilink(identity, target):
                line, column = line_column(scan_text, match.start())
                issues.append(
                    issue(
                        "NAV_TARGET_MISSING",
                        "error",
                        rel_path,
                        "Navigation wikilink target does not exist.",
                        line=line,
                        column=column,
                        target=target,
                        suggestion="Fix the navigation entry or create the target page.",
                    )
                )
    return issues


def sort_issues(issues: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        issues,
        key=lambda item: (
            item["file"].lower(),
            item.get("line", 0),
            item["code"],
        ),
    )


def summarize(issues: list[dict[str, Any]]) -> str:
    errors = sum(item["severity"] == "error" for item in issues)
    warnings = sum(item["severity"] == "warning" for item in issues)
    migration = [item for item in issues if item["code"] == MIGRATION_CODE]
    lines = [
        "# llm-wiki hard lint",
        "",
        f"Errors: {errors}",
        f"Warnings: {warnings}",
        f"Migration pending: {len(migration)}",
        "",
    ]
    if not issues:
        lines.append("No issues found.")
        return "\n".join(lines)
    visible = [item for item in issues if item["code"] != MIGRATION_CODE]
    visible.extend(migration[:10])
    for item in visible[:200]:
        location = f"{item['file']}:{item['line']}" if item.get("line") else item["file"]
        target = f" ({item['target']})" if item.get("target") else ""
        lines.append(
            f"- [{item['severity']}] {item['code']} {location} - {item['message']}{target}"
        )
    hidden_migration = max(0, len(migration) - 10)
    if hidden_migration:
        lines.append(f"- ... {hidden_migration} more migration-pending pages (use --json for all)")
    remaining = len(visible) - min(len(visible), 200)
    if remaining > 0:
        lines.append(f"- ... {remaining} more non-migration issues")
    return "\n".join(lines)


def report_json(root: Path, issues: list[dict[str, Any]]) -> str:
    return json.dumps(
        {
            "root": str(root),
            "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "layers": ["hard"],
            "summary": {
                "errors": sum(item["severity"] == "error" for item in issues),
                "warnings": sum(item["severity"] == "warning" for item in issues),
                "migration_pending": sum(item["code"] == MIGRATION_CODE for item in issues),
                "issues": len(issues),
            },
            "issues": issues,
        },
        ensure_ascii=False,
        indent=2,
    )


def write_out(root: Path, out_path: str, content: str) -> None:
    target = (root / out_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def run(options: Options) -> int:
    root = resolve_root()
    all_notes, identity_notes = build_notes(root)
    changed_paths = git_new_or_renamed(root) if options.changed else set()
    identity = build_identity(identity_notes)
    issues = sort_issues(
        [
            *lint_parse_errors(all_notes),
            *lint_frontmatter(all_notes, changed_paths),
            *lint_identity(identity),
            *lint_identity_hints(identity_notes, identity),
            *lint_wikilinks(root, identity),
            *lint_markdown_relative_links(root),
            *lint_navigation_targets(root, identity),
        ]
    )
    output = report_json(root, issues) if options.json_output else summarize(issues)
    if options.out:
        write_out(root, options.out, output)
    if not options.out or options.json_output or options.markdown:
        print(output)
    else:
        print(summarize(issues))
    return 1 if any(item["severity"] == "error" for item in issues) else 0


def main() -> int:
    try:
        return run(parse_args(sys.argv[1:]))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"lint-wiki internal error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
