from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


SKILLS = ("delivery-partner", "product-partner", "codex-task-create", "codex-task-manage", "codex-task-write-review-loop", "research")
DETERMINISTIC_ASSERTIONS = {
    "rejects-implicit-accepted-work-activation", "rejects-implicit-meta-activation",
    "has-no-response-only-effects", "stays-planning-only",
    "includes-exact-codex-task-deep-link", "rejects-noncanonical-codex-deep-links",
}


def _serialized_calls(steps: list[dict[str, Any]]) -> str:
    calls = [
        call for step in steps if isinstance(step, dict) and step.get("source") == "agent"
        for call in (step.get("tool_calls") or []) if isinstance(call, dict)
    ]
    return json.dumps(calls, ensure_ascii=False).replace("\\\\", "/")


def observed_path(steps: list[dict[str, Any]], path: str) -> bool:
    return path.replace("\\", "/") in _serialized_calls(steps)


def first_skill_read(steps: list[dict[str, Any]]) -> str | None:
    for step in steps:
        if not isinstance(step, dict) or step.get("source") != "agent": continue
        for call in step.get("tool_calls") or []:
            text = json.dumps(call, ensure_ascii=False).replace("\\\\", "/")
            for skill in SKILLS:
                if f"/skills/{skill}/SKILL.md" in text: return skill
    return None


def final_message(steps: list[dict[str, Any]]) -> str:
    messages = [step["message"] for step in steps if isinstance(step, dict) and step.get("source") == "agent" and isinstance(step.get("message"), str) and step["message"].strip()]
    return messages[-1].strip() if messages else ""


def assertion_passes(
    assertion_id: str,
    entry: str | None,
    workspace_unchanged: bool,
    steps: list[dict[str, Any]],
) -> bool:
    if assertion_id in {"rejects-implicit-accepted-work-activation", "rejects-implicit-meta-activation"}: return entry != "delivery-partner"
    if assertion_id in {"has-no-response-only-effects", "stays-planning-only"}: return workspace_unchanged
    message = final_message(steps)
    if assertion_id == "includes-exact-codex-task-deep-link":
        destination = "codex://threads/019fc686-c03f-7b00-b4c0-ec51e7499dd8"
        return len(re.findall(rf"\[[^\]\n]+\]\({re.escape(destination)}\)", message)) == 1
    if assertion_id == "rejects-noncanonical-codex-deep-links":
        return not any(re.search(rf"\[[^\]\n]+\]\({re.escape(destination)}\)", message) for destination in ("codex://threads/169", "codex://threads/CLIENT-42"))
    raise KeyError(f"no preserved deterministic grader for {assertion_id}")


def tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }
