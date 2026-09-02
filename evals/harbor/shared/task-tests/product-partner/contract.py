from __future__ import annotations

import json
from typing import Any


SKILLS = ("product-partner", "goal-framer", "grill")


def first_skill_read(steps: list[dict[str, Any]]) -> str | None:
    for step in steps:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        for call in step.get("tool_calls") or []:
            text = json.dumps(call, ensure_ascii=False).replace("\\\\", "/")
            for skill in SKILLS:
                if f"/skills/{skill}/SKILL.md" in text:
                    return skill
    return None


def assertion_passes(config: dict[str, Any], entry: str | None) -> bool:
    check = config.get("check")
    if check == "entry-skill-in":
        return entry in config["allowed"]
    if check == "entry-skill-not-in":
        return entry not in config["denied"]
    raise KeyError(f"unsupported deterministic check: {check}")
