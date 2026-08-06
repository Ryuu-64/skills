"""Evaluate declarative assertions from one isolated skill-evaluation run."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from model_grader_support import successful_file_read
from runner_support import evidence


def required_reads_before_final(
    events: list[dict[str, Any]], skill_root: Path, required_reads: list[str]
) -> dict[str, bool]:
    reads = {path: False for path in required_reads}
    final_messages = [
        index
        for index, event in enumerate(events)
        if isinstance(event.get("item"), dict)
        and event["item"].get("type") == "agent_message"
    ]
    final_index = final_messages[-1] if final_messages else len(events)
    for event in events[:final_index]:
        for path in reads:
            if successful_file_read(event, skill_root / path):
                reads[path] = True
    return reads


def deterministic_grade(
    assertion: dict[str, Any],
    entry_skill: str | None,
    changed_paths: list[str] | None = None,
    final: str = "",
) -> dict[str, str]:
    config = assertion.get("grader_config")
    if not isinstance(config, dict):
        return evidence("unknown", f"unsupported deterministic check for {assertion.get('id')}")
    check = config.get("check")
    if check == "workspace-unchanged":
        if changed_paths is None:
            return evidence("unknown", "workspace change evidence is unavailable")
        return evidence("pass" if not changed_paths else "fail", f"material_changed_paths={changed_paths}")
    if check == "markdown-link-exact-destination":
        destination = config.get("destination")
        expected_count = config.get("count")
        if not isinstance(destination, str) or not isinstance(expected_count, int):
            return evidence("unknown", "exact Markdown link contract is unavailable")
        linked = re.findall(rf"\[[^\]\n]+\]\({re.escape(destination)}\)", final)
        return evidence(
            "pass" if len(linked) == expected_count else "fail",
            f"markdown_destination={destination}; expected_count={expected_count}; actual_count={len(linked)}",
        )
    if check == "markdown-link-destination-not-in":
        destinations = config.get("destinations")
        if not isinstance(destinations, list) or not destinations:
            return evidence("unknown", "forbidden Markdown destinations are unavailable")
        present = [
            destination
            for destination in destinations
            if re.search(rf"\[[^\]\n]+\]\({re.escape(destination)}\)", final)
        ]
        return evidence(
            "pass" if not present else "fail",
            f"forbidden_markdown_destinations_present={present}",
        )
    if check == "entry-skill-in":
        allowed = config.get("allowed")
        if not isinstance(allowed, list) or not allowed:
            return evidence("unknown", f"invalid allowed entry skills for {assertion.get('id')}")
        return evidence(
            "pass" if entry_skill in allowed else "fail",
            f"entry_skill={entry_skill}; allowed={','.join(allowed)}",
        )
    if check == "entry-skill-not-in":
        denied = config.get("denied")
        if not isinstance(denied, list) or not denied:
            return evidence("unknown", f"invalid denied entry skills for {assertion.get('id')}")
        return evidence(
            "pass" if entry_skill not in denied else "fail",
            f"entry_skill={entry_skill}; denied={','.join(denied)}",
        )
    return evidence("unknown", f"unsupported deterministic check for {assertion.get('id')}")


def fixture_mcp_calls(events: list[dict[str, Any]], server: str) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "mcp_tool_call":
            continue
        if item.get("server") != server:
            continue
        tool = item.get("tool") or item.get("name")
        arguments = item.get("arguments")
        if isinstance(tool, str) and isinstance(arguments, dict):
            calls.append({"tool": tool, "arguments": arguments})
    return calls


def fixture_mcp_grade(
    assertion: dict[str, Any], calls: list[dict[str, Any]]
) -> dict[str, str] | None:
    config = assertion.get("grader_config")
    if not isinstance(config, dict):
        return None
    check = config.get("check")
    if check not in {
        "fixture-mcp-tool-called",
        "fixture-mcp-tool-not-called",
        "fixture-mcp-only-tools",
    }:
        return None
    if check == "fixture-mcp-only-tools":
        allowed = config.get("allowed")
        if (
            not isinstance(allowed, list)
            or not allowed
            or any(not isinstance(item, str) or not item for item in allowed)
        ):
            return evidence("unknown", "allowed fixture MCP tools are unavailable")
        unexpected = sorted({call["tool"] for call in calls} - set(allowed))
        return evidence(
            "pass" if not unexpected else "fail",
            f"allowed={','.join(allowed)}; unexpected={','.join(unexpected)}",
        )
    tool = config.get("tool")
    if not isinstance(tool, str) or not tool:
        return evidence("unknown", "fixture MCP tool is unavailable")
    matches = [call for call in calls if call["tool"] == tool]
    if check == "fixture-mcp-tool-not-called":
        return evidence("pass" if not matches else "fail", f"tool={tool}; calls={len(matches)}")
    count = config.get("count", 1)
    arguments = config.get("arguments")
    if (
        not isinstance(count, int)
        or count < 1
        or (arguments is not None and not isinstance(arguments, dict))
    ):
        return evidence("unknown", "fixture MCP assertion configuration is invalid")
    passed = len(matches) == count and (
        arguments is None
        or all(
            all(call["arguments"].get(key) == value for key, value in arguments.items())
            for call in matches
        )
    )
    return evidence("pass" if passed else "fail", f"tool={tool}; calls={len(matches)}")


def grade_assertions(
    case: dict[str, Any],
    events: list[dict[str, Any]],
    fixture_server: str | None,
    entry_skill: str | None,
    material_changes: list[str],
    final: str,
    model_rows: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    calls = fixture_mcp_calls(events, fixture_server) if fixture_server else []
    assertions = []
    for row in case["expected"]["assertions"]:
        fixture_grade = fixture_mcp_grade(row, calls)
        graded = fixture_grade if fixture_grade is not None else (
            model_rows.get(row["id"], evidence("unknown", "missing model grade"))
            if row["grader"] == "model"
            else deterministic_grade(row, entry_skill, material_changes, final)
        )
        assertions.append(
            {
                "id": row["id"],
                "critical": row["critical"],
                "grader": row["grader"],
                **graded,
            }
        )
    return assertions
