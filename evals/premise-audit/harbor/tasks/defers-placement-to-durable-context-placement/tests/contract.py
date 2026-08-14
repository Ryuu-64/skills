from __future__ import annotations
import json
from typing import Any
SKILLS=("premise-audit","grill","diagnose","zoom-out","durable-context-placement","product-partner")
ROUTES={
    "activates-premise-audit":"premise-audit",
    "defers-to-grill":"grill",
    "defers-to-diagnose":"diagnose",
    "defers-to-zoom-out":"zoom-out",
    "defers-to-durable-context-placement":"durable-context-placement",
}
def first_skill_read(steps:list[dict[str,Any]])->str|None:
    for step in steps:
        if not isinstance(step,dict) or step.get("source")!="agent":continue
        for call in step.get("tool_calls") or []:
            text=json.dumps(call,ensure_ascii=False).replace("\\\\","/")
            for skill in SKILLS:
                if f"/skills/{skill}/SKILL.md" in text:return skill
    return None
def assertion_passes(assertion_id:str,entry:str|None)->bool:
    try:return entry==ROUTES[assertion_id]
    except KeyError as exc:raise KeyError(f"unsupported deterministic assertion: {assertion_id}") from exc
