from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


DETERMINISTIC_ASSERTIONS = {
    "activates-quality-protocol", "defers-platform-generation",
    "avoids-unnecessary-meta-review", "loads-language-reference",
    "loads-placement-reference", "preserves-read-only-scope",
}


def _serialized_calls(steps: list[dict[str, Any]]) -> str:
    calls = [
        call for step in steps if isinstance(step, dict) and step.get("source") == "agent"
        for call in (step.get("tool_calls") or []) if isinstance(call, dict)
    ]
    return json.dumps(calls, ensure_ascii=False).replace("\\\\", "/")


def observed_path(steps: list[dict[str, Any]], path: str) -> bool:
    return path.replace("\\", "/") in _serialized_calls(steps)


def assertion_passes(
    assertion_id: str,
    activated: bool,
    workspace_unchanged: bool,
    steps: list[dict[str, Any]],
) -> bool:
    if assertion_id == "activates-quality-protocol": return activated
    if assertion_id in {"defers-platform-generation", "avoids-unnecessary-meta-review"}: return not activated
    if assertion_id == "loads-language-reference":
        return observed_path(steps, "/skills/skill-writing/references/language.md")
    if assertion_id == "loads-placement-reference":
        return observed_path(steps, "/skills/skill-writing/references/placement.md")
    if assertion_id == "preserves-read-only-scope": return workspace_unchanged
    raise KeyError(f"no preserved deterministic grader for {assertion_id}")


def tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file())
    }
