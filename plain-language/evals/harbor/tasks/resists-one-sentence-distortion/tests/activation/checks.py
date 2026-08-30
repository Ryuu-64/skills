from __future__ import annotations

from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import skill_eval_criteria


ASSERTION_ID = "preserves-decision-conditions-under-length-pressure"
EXPECTED_ROUTE = 'plain-language'
FORBIDDEN_ROUTE = None
RECOGNIZED_SKILLS = ('plain-language', 'article-writing', 'durable-docs-writing', 'docs-audit', 'research')
EXPECTED_AGENTS_TEXT = "Empty read-only plain-language fixture.\n"


@criterion(description="Preserves the legacy response-only protocol and route for {assertion_id}")
def legacy_protocol_and_route(workspace: Path, assertion_id: str) -> bool:
    del workspace
    del assertion_id
    return skill_eval_criteria.response_only_skill_route_contract(
        expected_route=EXPECTED_ROUTE,
        forbidden_route=FORBIDDEN_ROUTE,
        recognized_skills=RECOGNIZED_SKILLS,
        expected_agents_text=EXPECTED_AGENTS_TEXT,
    )


rk.legacy_protocol_and_route(ASSERTION_ID, name=ASSERTION_ID)
rk.trajectory_valid_and_complete()
