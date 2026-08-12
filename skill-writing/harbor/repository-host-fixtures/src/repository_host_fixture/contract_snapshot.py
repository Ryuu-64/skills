from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


SUPPORTED_PLATFORMS = ("github", "gitlab")


class ContractSnapshotError(ValueError):
    """An official tools/list capture is incomplete or internally inconsistent."""


def read_json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ContractSnapshotError(f"cannot read contract snapshot {path}: {error}") from error
    if not isinstance(value, dict):
        raise ContractSnapshotError(f"contract snapshot must contain an object: {path}")
    return value


def require_non_empty_string(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractSnapshotError(f"{field} must be a non-empty string")
    return value


def validate_capture_time(value: object) -> None:
    captured_at = require_non_empty_string(value, "captured_at")
    try:
        parsed = datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
    except ValueError as error:
        raise ContractSnapshotError("captured_at must be an ISO 8601 timestamp") from error
    if parsed.tzinfo is None:
        raise ContractSnapshotError("captured_at must include a UTC offset")


def validate_tool(tool: object, *, page_number: int, tool_number: int) -> str:
    field = f"tools_list.pages[{page_number}].response.result.tools[{tool_number}]"
    if not isinstance(tool, dict):
        raise ContractSnapshotError(f"{field} must be an object")
    name = require_non_empty_string(tool.get("name"), f"{field}.name")
    require_non_empty_string(tool.get("description"), f"{field}.description")
    if not isinstance(tool.get("inputSchema"), dict):
        raise ContractSnapshotError(f"{field}.inputSchema must be an object")
    for optional_schema in ("outputSchema", "annotations"):
        if optional_schema in tool and not isinstance(tool[optional_schema], dict):
            raise ContractSnapshotError(f"{field}.{optional_schema} must be an object when present")
    return name


def tools_by_name(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    if snapshot.get("schema_version") != 1:
        raise ContractSnapshotError("schema_version must equal 1")
    platform = snapshot.get("platform")
    if platform not in SUPPORTED_PLATFORMS:
        expected = ", ".join(SUPPORTED_PLATFORMS)
        raise ContractSnapshotError(f"platform must be one of: {expected}")
    upstream = snapshot.get("upstream")
    if not isinstance(upstream, dict):
        raise ContractSnapshotError("upstream must be an object")
    for key in ("repository", "version", "revision"):
        require_non_empty_string(upstream.get(key), f"upstream.{key}")
    validate_capture_time(snapshot.get("captured_at"))

    tools_list = snapshot.get("tools_list")
    if not isinstance(tools_list, dict):
        raise ContractSnapshotError("tools_list must be an object")
    pages = tools_list.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ContractSnapshotError("tools_list.pages must be a non-empty list")

    tools: dict[str, dict[str, Any]] = {}
    expected_cursor: str | None = None
    for page_number, page in enumerate(pages):
        field = f"tools_list.pages[{page_number}]"
        if not isinstance(page, dict):
            raise ContractSnapshotError(f"{field} must be an object")
        request = page.get("request")
        response = page.get("response")
        if not isinstance(request, dict) or not isinstance(response, dict):
            raise ContractSnapshotError(f"{field} must contain request and response objects")
        if request.get("jsonrpc") != "2.0" or request.get("method") != "tools/list":
            raise ContractSnapshotError(f"{field}.request must be a JSON-RPC tools/list request")
        if "id" not in request:
            raise ContractSnapshotError(f"{field}.request.id is required")
        params = request.get("params", {})
        if not isinstance(params, dict):
            raise ContractSnapshotError(f"{field}.request.params must be an object")
        request_cursor = params.get("cursor")
        if request_cursor != expected_cursor:
            raise ContractSnapshotError(
                f"{field}.request cursor {request_cursor!r} does not match {expected_cursor!r}"
            )
        if response.get("jsonrpc") != "2.0" or response.get("id") != request.get("id"):
            raise ContractSnapshotError(f"{field}.response must match the JSON-RPC request id")
        result = response.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
            raise ContractSnapshotError(f"{field}.response.result.tools must be a list")
        for tool_number, tool in enumerate(result["tools"]):
            name = validate_tool(tool, page_number=page_number, tool_number=tool_number)
            if name in tools:
                raise ContractSnapshotError(f"duplicate tool name across tools/list pages: {name}")
            tools[name] = tool
        next_cursor = result.get("nextCursor")
        if next_cursor is not None:
            expected_cursor = require_non_empty_string(next_cursor, f"{field}.response.result.nextCursor")
        else:
            expected_cursor = None
            if page_number != len(pages) - 1:
                raise ContractSnapshotError(f"{field} has no nextCursor but another page follows")
    if expected_cursor is not None:
        raise ContractSnapshotError("tools_list.pages ends before the advertised nextCursor")
    return tools


def compare_contracts(
    accepted_snapshot: dict[str, Any], current_capture: dict[str, Any]
) -> dict[str, object]:
    accepted_tools = tools_by_name(accepted_snapshot)
    current_tools = tools_by_name(current_capture)
    if current_capture["platform"] != accepted_snapshot["platform"]:
        raise ContractSnapshotError("cannot compare captures from different platforms")
    if current_capture["upstream"]["repository"] != accepted_snapshot["upstream"]["repository"]:
        raise ContractSnapshotError("cannot compare captures from different upstream repositories")
    accepted_names = set(accepted_tools)
    current_names = set(current_tools)
    changed = []
    for name in sorted(accepted_names & current_names):
        before = accepted_tools[name]
        after = current_tools[name]
        if before != after:
            changed.append(
                {
                    "name": name,
                    "fields": sorted(
                        key
                        for key in set(before) | set(after)
                        if key != "name" and before.get(key) != after.get(key)
                    ),
                    "before": before,
                    "after": after,
                }
            )
    return {
        "accepted": accepted_snapshot["upstream"],
        "current": current_capture["upstream"],
        "added": sorted(current_names - accepted_names),
        "removed": sorted(accepted_names - current_names),
        "changed": changed,
    }


def has_drift(report: dict[str, object]) -> bool:
    return any(report[key] for key in ("added", "removed", "changed"))


def validate_tool_selection(
    snapshot: dict[str, Any], selection: dict[str, Any]
) -> list[str]:
    tools = tools_by_name(snapshot)
    if selection.get("schema_version") != 1:
        raise ContractSnapshotError("selection schema_version must equal 1")
    if selection.get("platform") != snapshot["platform"]:
        raise ContractSnapshotError("selection platform must match its contract snapshot")
    if selection.get("upstream") != snapshot["upstream"]:
        raise ContractSnapshotError("selection upstream must match its contract snapshot")
    contract_snapshot = require_non_empty_string(
        selection.get("contract_snapshot"), "selection.contract_snapshot"
    )
    if Path(contract_snapshot).name != contract_snapshot:
        raise ContractSnapshotError("selection.contract_snapshot must be a file name")
    enabled_tools = selection.get("enabled_tools")
    if not isinstance(enabled_tools, list) or not enabled_tools:
        raise ContractSnapshotError("selection.enabled_tools must be a non-empty list")
    names: list[str] = []
    for index, value in enumerate(enabled_tools):
        name = require_non_empty_string(value, f"selection.enabled_tools[{index}]")
        if name in names:
            raise ContractSnapshotError(f"duplicate selected tool: {name}")
        if name not in tools:
            raise ContractSnapshotError(f"selected tool is absent from contract snapshot: {name}")
        names.append(name)
    return names


def parser() -> argparse.ArgumentParser:
    command_parser = argparse.ArgumentParser(
        description="Validate or compare complete official MCP tools/list captures."
    )
    subcommands = command_parser.add_subparsers(dest="command", required=True)
    validate = subcommands.add_parser("validate")
    validate.add_argument("snapshot", type=Path)
    validate_selection = subcommands.add_parser("validate-selection")
    validate_selection.add_argument("snapshot", type=Path)
    validate_selection.add_argument("selection", type=Path)
    compare = subcommands.add_parser("compare")
    compare.add_argument("accepted_snapshot", type=Path)
    compare.add_argument("current_capture", type=Path)
    return command_parser


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    try:
        if arguments.command == "validate":
            tools = tools_by_name(read_json_object(arguments.snapshot))
            print(json.dumps({"valid": True, "tool_count": len(tools)}, sort_keys=True))
            return 0
        if arguments.command == "validate-selection":
            tools = validate_tool_selection(
                read_json_object(arguments.snapshot),
                read_json_object(arguments.selection),
            )
            print(json.dumps({"valid": True, "tool_count": len(tools)}, sort_keys=True))
            return 0
        report = compare_contracts(
            read_json_object(arguments.accepted_snapshot),
            read_json_object(arguments.current_capture),
        )
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        return 1 if has_drift(report) else 0
    except ContractSnapshotError as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
