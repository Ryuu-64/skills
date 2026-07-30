#!/usr/bin/env python3
"""Select one approved task from a human-owned queue without mutating it."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterable


SCHEMA_VERSION = 1
MAX_ITEMS = 256
MAX_ITEM_BYTES = 256 * 1024
MAX_PINNED_BYTES = 64 * 1024
ITEM_SUFFIX = ".task.md"
ITEM_ID = re.compile(r"^[a-z0-9](?:[a-z0-9._-]{0,78}[a-z0-9])?$")
VERSION = re.compile(r"^sha256:[0-9a-f]{64}$")
READINESS = {"inbox", "needs_clarification", "ready", "parked"}
PRIORITY = {"high", "normal", "low"}
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}
FRONTMATTER_KEYS = {"readiness", "priority", "depends_on"}
OUTCOME_HEADINGS = {"outcome", "目标", "想达到的结果"}
EVIDENCE_HEADINGS = {"completion evidence", "完成证据"}


class QueueError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def emit(value: dict[str, Any], stream: Any = sys.stdout) -> None:
    json.dump(value, stream, ensure_ascii=False, sort_keys=True)
    stream.write("\n")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def scope_key(root: Path) -> str:
    digest = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16]
    return f"queue-{digest}"


def require_item_id(value: str, *, field: str = "item_id") -> str:
    if not ITEM_ID.fullmatch(value):
        raise QueueError(
            "INVALID_ITEM_ID",
            f"{field} must be 1-80 lowercase ASCII letters, digits, dot, underscore, or hyphen",
        )
    return value


def queue_root(value: str) -> Path:
    candidate = Path(value).expanduser()
    if candidate.is_symlink():
        raise QueueError(
            "UNSAFE_QUEUE_ROOT",
            "queue root must not be a symlink",
        )
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as error:
        raise QueueError("QUEUE_ROOT_NOT_FOUND", str(error)) from error
    if not resolved.is_dir():
        raise QueueError("UNSAFE_QUEUE_ROOT", "queue root must be a directory")
    return resolved


def read_limited(path: Path, limit: int, code: str) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise QueueError(code, f"unsafe file: {path.name}")
    try:
        size = path.stat().st_size
    except OSError as error:
        raise QueueError(code, str(error)) from error
    if size > limit:
        raise QueueError(code, f"{path.name} exceeds {limit} bytes")
    try:
        value = path.read_bytes()
    except OSError as error:
        raise QueueError(code, str(error)) from error
    if len(value) > limit:
        raise QueueError(code, f"{path.name} exceeds {limit} bytes")
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise QueueError("INVALID_ITEM", "missing opening frontmatter marker")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise QueueError("INVALID_ITEM", "missing closing frontmatter marker") from error

    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        if ":" not in line:
            raise QueueError("INVALID_ITEM", f"invalid frontmatter line: {line}")
        key, value = line.split(":", 1)
        key = key.strip()
        if key not in FRONTMATTER_KEYS:
            raise QueueError("INVALID_ITEM", f"unknown frontmatter key: {key}")
        if key in fields:
            raise QueueError("INVALID_ITEM", f"duplicate frontmatter key: {key}")
        fields[key] = value.strip()

    missing = sorted(FRONTMATTER_KEYS - set(fields))
    if missing:
        raise QueueError("INVALID_ITEM", f"missing frontmatter keys: {missing}")
    return fields, lines[end + 1 :]


def extract_section(
    lines: list[str],
    *,
    level: int,
    headings: set[str],
) -> str:
    start = -1
    marker = "#" * level
    for index, line in enumerate(lines):
        match = re.fullmatch(r"(#{1,6})\s+(.+?)\s*", line)
        if (
            match
            and match.group(1) == marker
            and match.group(2).strip().lower() in headings
        ):
            start = index + 1
            break
    if start < 0:
        return ""
    end = len(lines)
    for index in range(start, len(lines)):
        if re.match(r"^#{1,6}\s+", lines[index]):
            end = index
            break
    return "\n".join(lines[start:end]).strip()


def base_item(item_id: str, path: Path, digest: str) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "path": str(path),
        "content_digest": digest,
        "input_version": f"sha256:{digest}",
        "readiness": "unknown",
        "priority": "unknown",
        "depends_on": [],
        "outcome": "",
        "completion_evidence": "",
        "valid": False,
        "eligible": False,
        "reasons": [],
    }


def parse_item(path: Path, item_id: str) -> dict[str, Any]:
    raw = read_limited(path, MAX_ITEM_BYTES, "INVALID_ITEM")
    digest = sha256_bytes(raw)
    item = base_item(item_id, path, digest)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        item["reasons"].append("invalid_utf8")
        return item

    try:
        fields, body_lines = parse_frontmatter(text)
        readiness = fields["readiness"]
        priority = fields["priority"]
        if readiness not in READINESS:
            raise QueueError(
                "INVALID_ITEM",
                f"readiness must be one of {sorted(READINESS)}",
            )
        if priority not in PRIORITY:
            raise QueueError(
                "INVALID_ITEM",
                f"priority must be one of {sorted(PRIORITY)}",
            )
        try:
            dependencies = json.loads(fields["depends_on"])
        except json.JSONDecodeError as error:
            raise QueueError(
                "INVALID_ITEM",
                "depends_on must be an inline JSON array",
            ) from error
        if not isinstance(dependencies, list) or any(
            not isinstance(value, str) for value in dependencies
        ):
            raise QueueError(
                "INVALID_ITEM",
                "depends_on must be an array of item IDs",
            )
        if len(dependencies) != len(set(dependencies)):
            raise QueueError("INVALID_ITEM", "depends_on contains duplicate IDs")
        for dependency in dependencies:
            require_item_id(dependency, field="dependency")
            if dependency == item_id:
                raise QueueError("INVALID_ITEM", "item cannot depend on itself")

        outcome = extract_section(
            body_lines,
            level=1,
            headings=OUTCOME_HEADINGS,
        )
        evidence = extract_section(
            body_lines,
            level=2,
            headings=EVIDENCE_HEADINGS,
        )
        item.update(
            {
                "readiness": readiness,
                "priority": priority,
                "depends_on": dependencies,
                "outcome": outcome,
                "completion_evidence": evidence,
                "valid": True,
            }
        )
        if readiness == "ready" and not outcome:
            item["valid"] = False
            item["reasons"].append("missing_outcome")
        if readiness == "ready" and not evidence:
            item["valid"] = False
            item["reasons"].append("missing_completion_evidence")
    except QueueError as error:
        item["reasons"].append(error.message)
    return item


def parse_ref(value: str, *, option: str) -> tuple[str, str]:
    if "=" not in value:
        raise QueueError(
            "INVALID_REFERENCE",
            f"{option} must use ITEM_ID=sha256:<64 hex> format",
        )
    item_id, version = value.split("=", 1)
    require_item_id(item_id)
    if not VERSION.fullmatch(version):
        raise QueueError(
            "INVALID_REFERENCE",
            f"{option} must use ITEM_ID=sha256:<64 hex> format",
        )
    return item_id, version


def parse_refs(values: Iterable[str], *, option: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for value in values:
        item_id, version = parse_ref(value, option=option)
        if item_id in result:
            raise QueueError(
                "INVALID_REFERENCE",
                f"{option} contains duplicate item ID: {item_id}",
            )
        result[item_id] = version
    return result


def load_pinned(root: Path) -> list[str]:
    path = root / "pinned-next.json"
    if not path.exists():
        return []
    raw = read_limited(path, MAX_PINNED_BYTES, "INVALID_PINNED_FILE")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise QueueError(
            "INVALID_PINNED_FILE",
            "pinned-next.json must be a UTF-8 JSON array",
        ) from error
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise QueueError(
            "INVALID_PINNED_FILE",
            "pinned-next.json must be an array of item IDs",
        )
    if len(value) != len(set(value)):
        raise QueueError(
            "INVALID_PINNED_FILE",
            "pinned-next.json contains duplicate item IDs",
        )
    for item_id in value:
        try:
            require_item_id(item_id)
        except QueueError as error:
            raise QueueError("INVALID_PINNED_FILE", error.message) from error
    return value


def make_selection(
    item: dict[str, Any],
    *,
    root: Path,
    selection_source: str,
) -> dict[str, Any]:
    digest = str(item["content_digest"])
    return {
        "item_id": item["item_id"],
        "path": item["path"],
        "input_version": item["input_version"],
        "goal_id": f"queue-{item['item_id']}-{digest[:12]}",
        "scope_key": scope_key(root),
        "selection_source": selection_source,
        "priority": item["priority"],
        "depends_on": item["depends_on"],
        "outcome": item["outcome"],
        "completion_evidence": item["completion_evidence"],
    }


def identity(args: argparse.Namespace) -> dict[str, Any]:
    root = queue_root(args.queue_root)
    return {
        "schema_version": SCHEMA_VERSION,
        "queue_root": str(root),
        "scope_key": scope_key(root),
    }


def select(args: argparse.Namespace) -> dict[str, Any]:
    root = queue_root(args.queue_root)
    paths = sorted(root.glob(f"*{ITEM_SUFFIX}"))
    if len(paths) > MAX_ITEMS:
        raise QueueError(
            "QUEUE_TOO_LARGE",
            f"queue contains more than {MAX_ITEMS} item files",
        )

    items: list[dict[str, Any]] = []
    for path in paths:
        if path.is_symlink() or path.parent != root:
            raise QueueError("UNSAFE_ITEM_PATH", f"unsafe item path: {path.name}")
        item_id = path.name[: -len(ITEM_SUFFIX)]
        require_item_id(item_id)
        items.append(parse_item(path, item_id))

    by_id = {str(item["item_id"]): item for item in items}
    active_refs = parse_refs(args.active_ref, option="--active-ref")
    completed_refs = parse_refs(args.completed_ref, option="--completed-ref")
    pinned = load_pinned(root)
    reasons: list[str] = []

    for item in items:
        item_id = str(item["item_id"])
        version = str(item["input_version"])
        if completed_refs.get(item_id) == version:
            item["reasons"].append("completed_exact_version")
            continue
        if not item["valid"]:
            continue
        if item["readiness"] != "ready":
            item["reasons"].append(f"readiness:{item['readiness']}")
            continue
        for dependency in item["depends_on"]:
            dependency_item = by_id.get(dependency)
            if dependency_item is None:
                item["reasons"].append(f"dependency_unknown:{dependency}")
                continue
            if completed_refs.get(dependency) != dependency_item["input_version"]:
                item["reasons"].append(f"dependency_incomplete:{dependency}")
        if not item["reasons"]:
            item["eligible"] = True

    base = {
        "schema_version": SCHEMA_VERSION,
        "queue_root": str(root),
        "pinned": pinned,
        "items": items,
        "active": None,
        "selection": None,
        "reasons": reasons,
    }

    if len(active_refs) > 1:
        base.update(
            {
                "state": "blocked",
                "reasons": ["wip_limit_exceeded"],
            }
        )
        return base

    if active_refs:
        item_id, active_version = next(iter(active_refs.items()))
        active_item = by_id.get(item_id)
        if active_item is None:
            base.update(
                {
                    "state": "needs_user",
                    "reasons": ["active_item_missing"],
                }
            )
            return base
        if active_item["input_version"] != active_version:
            base.update(
                {
                    "state": "needs_user",
                    "active": {
                        "item_id": item_id,
                        "recorded_input_version": active_version,
                        "current_input_version": active_item["input_version"],
                        "path": active_item["path"],
                    },
                    "reasons": ["active_input_changed"],
                }
            )
            return base
        base.update(
            {
                "state": "active",
                "active": {
                    "item_id": item_id,
                    "input_version": active_version,
                    "path": active_item["path"],
                },
            }
        )
        return base

    unfinished_pinned = []
    for item_id in pinned:
        item = by_id.get(item_id)
        if item is None:
            unfinished_pinned.append(item_id)
        elif completed_refs.get(item_id) != item["input_version"]:
            unfinished_pinned.append(item_id)
    if unfinished_pinned:
        for item_id in unfinished_pinned:
            item = by_id.get(item_id)
            if item is not None and item["eligible"]:
                base.update(
                    {
                        "state": "selected",
                        "selection": make_selection(
                            item,
                            root=root,
                            selection_source="pinned",
                        ),
                    }
                )
                return base
        base.update(
            {
                "state": "blocked",
                "reasons": ["pinned_items_not_dispatchable"],
            }
        )
        return base

    eligible = [item for item in items if item["eligible"]]
    eligible.sort(
        key=lambda item: (
            PRIORITY_ORDER[str(item["priority"])],
            str(item["item_id"]),
        )
    )
    if eligible:
        base.update(
            {
                "state": "selected",
                "selection": make_selection(
                    eligible[0],
                    root=root,
                    selection_source="priority",
                ),
            }
        )
        return base

    blocked_ready = any(
        item["readiness"] == "ready"
        and completed_refs.get(str(item["item_id"])) != item["input_version"]
        for item in items
    )
    base.update(
        {
            "state": "blocked" if blocked_ready else "empty",
            "reasons": ["no_dispatchable_ready_item"] if blocked_ready else [],
        }
    )
    return base


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    identity_parser = subparsers.add_parser(
        "identity",
        help="resolve the exact queue root and its stable scope key",
    )
    identity_parser.add_argument("--queue-root", required=True)
    identity_parser.set_defaults(handler=identity)
    select_parser = subparsers.add_parser(
        "select",
        help="scan the queue and select at most one item",
    )
    select_parser.add_argument("--queue-root", required=True)
    select_parser.add_argument("--active-ref", action="append", default=[])
    select_parser.add_argument("--completed-ref", action="append", default=[])
    select_parser.set_defaults(handler=select)
    return parser


def main() -> int:
    parser = build_parser()
    try:
        args = parser.parse_args()
        emit(args.handler(args))
        return 0
    except QueueError as error:
        emit(
            {
                "schema_version": SCHEMA_VERSION,
                "error": error.code,
                "message": error.message,
            },
            stream=sys.stderr,
        )
        return error.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
