from __future__ import annotations

from copy import deepcopy
from typing import Iterable, Optional

from bounded_execution import new_execution_runtime


class TransitionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def initial_snapshot(
    *,
    goal_id: str,
    objective: str,
    scope: list[str],
    non_goals: list[str],
    completion_evidence: list[str],
    stop_conditions: list[str],
    writer_policy: str,
    review_policy: str,
    topology_kind: str,
    max_total_workers: int,
    max_active_workers: int,
    retry_budget: int,
    queue_scope_key: Optional[str],
    queue_item_id: Optional[str],
    queue_input_version: Optional[str],
    scope_contract: dict[str, object],
    requirement_ref: dict[str, object],
    execution_lease: dict[str, object],
    now: float,
) -> dict[str, object]:
    goal_contract = {
        "goal_id": goal_id,
        "objective": objective,
        "scope": scope,
        "non_goals": non_goals,
        "completion_evidence": completion_evidence,
        "stop_conditions": stop_conditions,
        "review_policy": review_policy,
    }
    if queue_scope_key is not None:
        goal_contract.update(
            {
                "queue_scope_key": queue_scope_key,
                "queue_item_id": queue_item_id,
                "queue_input_version": queue_input_version,
            }
        )
    return {
        "schema_version": 1,
        "goal_status": "running",
        "goal_contract": goal_contract,
        "topology": {
            "kind": topology_kind,
            "max_total_workers": max_total_workers,
            "max_active_workers": max_active_workers,
            "state_backend": "local-sqlite",
            "dispatch_frozen": False,
        },
        "work_items": [],
        "attempts": [],
        "claims": [],
        "external_effects": [],
        "reviews": [],
        "budget": {
            "retry_remaining": retry_budget,
            "no_progress_count": 0,
        },
        "artifacts": [],
        "blockers": [],
        "pending_reconciliation": [],
        "coordinator_writer_policy": writer_policy,
        "scope_deviations": [],
        "completion_gaps": [],
        "continuation_scan": None,
        "scope_contract": deepcopy(scope_contract),
        "accepted_requirement_ref": deepcopy(requirement_ref),
        "execution_lease": new_execution_runtime(execution_lease, now=now),
        "cycles": [],
        "usage_records": [],
        "pending_decisions": [],
        "cancellation_intents": [],
    }


def dispatch_identity(
    *,
    goal_id: str,
    work_item_id: str,
    attempt_id: str,
    worker_id: str,
    task_handle: str,
    input_version: str,
    effect_id: str,
) -> dict[str, str]:
    return {
        "effect_id": effect_id,
        "goal_id": goal_id,
        "work_item_id": work_item_id,
        "attempt_id": attempt_id,
        "worker_id": worker_id,
        "task_handle": task_handle,
        "input_version": input_version,
    }


def _unique_record(
    records: Iterable[object],
    *,
    key: str,
    value: str,
    missing_code: str,
) -> dict[str, object]:
    matches = [
        record
        for record in records
        if isinstance(record, dict) and record.get(key) == value
    ]
    if len(matches) != 1:
        raise TransitionError(
            missing_code,
            f"expected exactly one {key}={value}",
        )
    return matches[0]


def _reject_existing(
    records: Iterable[object],
    *,
    key: str,
    value: str,
    code: str,
) -> None:
    if any(
        isinstance(record, dict) and record.get(key) == value
        for record in records
    ):
        raise TransitionError(code, f"{key}={value} already exists")


def validate_work_identity(
    snapshot: dict[str, object],
    *,
    work_item_id: str,
    work_status: str,
    attempt_status: str,
    claim_status: str,
) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    work_item = _unique_record(
        snapshot["work_items"],
        key="work_item_id",
        value=work_item_id,
        missing_code="WORK_ITEM_NOT_FOUND",
    )
    if work_item.get("state") != work_status:
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            f"work item {work_item_id} must be {work_status}",
        )
    attempts = [
        item
        for item in snapshot["attempts"]
        if isinstance(item, dict)
        and item.get("work_item_id") == work_item_id
        and item.get("status") == attempt_status
    ]
    if len(attempts) != 1:
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            f"work item {work_item_id} requires one {attempt_status} attempt",
        )
    attempt = attempts[0]
    attempt_id = str(attempt.get("attempt_id"))
    goal_contract = snapshot.get("goal_contract")
    expected_goal_id = (
        str(goal_contract.get("goal_id"))
        if isinstance(goal_contract, dict) and goal_contract.get("goal_id")
        else ""
    )
    worker_id = attempt.get("worker_id")
    task_handle = attempt.get("task_handle")
    input_version = attempt.get("input_version")
    if (
        not expected_goal_id
        or not isinstance(worker_id, str)
        or not worker_id
        or not isinstance(task_handle, str)
        or not task_handle
        or not isinstance(input_version, str)
        or not input_version
        or work_item.get("input_version") != input_version
    ):
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            f"attempt {attempt_id} identity is incomplete",
        )
    effects = [
        item
        for item in snapshot["external_effects"]
        if isinstance(item, dict) and item.get("attempt_id") == attempt_id
    ]
    if (
        len(effects) != 1
        or effects[0].get("work_item_id") != work_item_id
        or effects[0].get("status") != "acknowledged"
        or effects[0].get("goal_id") != expected_goal_id
        or effects[0].get("worker_id") != worker_id
        or effects[0].get("task_handle") != task_handle
        or effects[0].get("input_version") != input_version
    ):
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            f"attempt {attempt_id} requires one paired acknowledged effect",
        )
    effect = effects[0]
    expected_claims = work_item.get("write_and_resource_claims")
    if (
        not isinstance(expected_claims, list)
        or any(not isinstance(item, str) or not item for item in expected_claims)
    ):
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            f"work item {work_item_id} has no claim contract",
        )
    claims = [
        item
        for item in snapshot["claims"]
        if isinstance(item, dict) and item.get("attempt_id") == attempt_id
    ]
    if (
        len(claims) != len(expected_claims)
        or {item.get("scope") for item in claims} != set(expected_claims)
        or any(
            item.get("work_item_id") != work_item_id
            or item.get("status") != claim_status
            or item.get("owner_id") != worker_id
            for item in claims
        )
    ):
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            f"attempt {attempt_id} claims do not match work item {work_item_id}",
        )
    return work_item, attempt, effect


def begin_dispatch(
    snapshot: dict[str, object],
    *,
    coordinator_id: str,
    goal_id: str,
    work_item_id: str,
    attempt_id: str,
    worker_id: str,
    task_handle: str,
    surface: str,
    input_version: str,
    effect_id: str,
    role: str,
    claims: list[str],
    gap_id: Optional[str] = None,
    deliverables: Optional[list[str]] = None,
    verification: Optional[list[str]] = None,
) -> tuple[dict[str, object], dict[str, str]]:
    value = deepcopy(snapshot)
    topology = value["topology"]
    if value["goal_status"] != "running":
        raise TransitionError("GOAL_NOT_RUNNING", "goal is not running")
    if not isinstance(topology, dict) or topology.get("state_backend") != "local-sqlite":
        raise TransitionError(
            "STATE_BACKEND_MISMATCH",
            "semantic dispatch requires local-sqlite state",
        )
    if topology.get("dispatch_frozen") is not False:
        raise TransitionError("DISPATCH_FROZEN", "dispatch is frozen")
    if value["pending_reconciliation"]:
        raise TransitionError(
            "RECONCILIATION_REQUIRED",
            "pending reconciliation must be empty",
        )
    if (
        value["coordinator_writer_policy"] == "forbidden"
        and surface == "current"
        and worker_id == coordinator_id
    ):
        raise TransitionError(
            "WRITER_POLICY_FORBIDDEN",
            "the coordinator cannot become Writer while policy is forbidden",
        )

    _reject_existing(
        value["external_effects"],
        key="effect_id",
        value=effect_id,
        code="EFFECT_EXISTS",
    )
    existing_work_items = [
        item
        for item in value["work_items"]
        if isinstance(item, dict) and item.get("work_item_id") == work_item_id
    ]
    if len(existing_work_items) > 1:
        raise TransitionError(
            "WORK_ITEM_EXISTS",
            f"work_item_id={work_item_id} is duplicated",
        )
    retry_work_item = existing_work_items[0] if existing_work_items else None
    if retry_work_item is not None and retry_work_item.get("state") != "failed":
        raise TransitionError(
            "WORK_ITEM_EXISTS",
            f"work_item_id={work_item_id} already exists",
        )
    if (
        retry_work_item is not None
        and retry_work_item.get("input_version") != input_version
    ):
        raise TransitionError(
            "WORK_INPUT_DRIFT",
            "retry input_version must match the failed work item",
        )
    _reject_existing(
        value["attempts"],
        key="attempt_id",
        value=attempt_id,
        code="ATTEMPT_EXISTS",
    )
    active_claims = {
        str(record.get("scope"))
        for record in value["claims"]
        if isinstance(record, dict) and record.get("status") == "active"
    }
    overlap = sorted(active_claims.intersection(claims))
    if overlap:
        raise TransitionError(
            "CLAIM_CONFLICT",
            f"active claims already cover {overlap}",
        )
    completion_gaps = value.get("completion_gaps", [])
    if not isinstance(completion_gaps, list):
        raise TransitionError(
            "INVALID_CONTINUATION_STATE",
            "completion_gaps must be a list",
        )
    ready_gaps = [
        gap
        for gap in completion_gaps
        if isinstance(gap, dict)
        and gap.get("classification") in {"executable", "scoutable"}
        and gap.get("covered_by_work_item") is None
    ]
    selected_gap: Optional[dict[str, object]] = None
    if ready_gaps:
        if gap_id is None:
            raise TransitionError(
                "COMPLETION_GAP_REQUIRED",
                "dispatch must cover one ready completion gap",
            )
        matches = [gap for gap in ready_gaps if gap.get("gap_id") == gap_id]
        if len(matches) != 1:
            raise TransitionError(
                "COMPLETION_GAP_NOT_READY",
                "gap ID is not one uncovered executable or scoutable gap",
            )
        if (
            not deliverables
            or not verification
            or not claims
            or any(
                not isinstance(item, str) or not item.strip()
                for items in (deliverables, verification, claims)
                for item in items
            )
        ):
            raise TransitionError(
                "WORK_CONTRACT_INCOMPLETE",
                "gap dispatch requires deliverables, verification, and claims",
            )
        selected_gap = matches[0]
    elif gap_id is not None:
        raise TransitionError(
            "COMPLETION_GAP_NOT_READY",
            "gap ID is not one uncovered executable or scoutable gap",
        )

    identity = dispatch_identity(
        goal_id=goal_id,
        work_item_id=work_item_id,
        attempt_id=attempt_id,
        worker_id=worker_id,
        task_handle=task_handle,
        input_version=input_version,
        effect_id=effect_id,
    )
    if gap_id is not None:
        identity["completion_gap_id"] = gap_id
    work_item_record = {
            "work_item_id": work_item_id,
            "role": role,
            "state": "claimed",
            "input_version": input_version,
            "write_and_resource_claims": claims,
            "deliverables": list(deliverables or []),
            "verification": list(verification or []),
            "completion_gap_id": gap_id,
        }
    if retry_work_item is None:
        value["work_items"].append(work_item_record)
    else:
        retry_work_item.update(work_item_record)
    if selected_gap is not None:
        selected_gap["classification"] = "running"
        selected_gap["covered_by_work_item"] = work_item_id
        selected_gap["blocker"] = None
        selected_gap["recheck_trigger"] = "worker handback"
        continuation_scan = value.get("continuation_scan")
        if isinstance(continuation_scan, dict):
            continuation_scan["stale"] = True
            continuation_scan["derived_work_items"] = [
                gap.get("covered_by_work_item")
                for gap in completion_gaps
                if isinstance(gap, dict)
                and gap.get("covered_by_work_item") is not None
            ]
    value["attempts"].append(
        {
            "attempt_id": attempt_id,
            "work_item_id": work_item_id,
            "worker_id": worker_id,
            "task_handle": task_handle,
            "surface": surface,
            "role_owner": role,
            "ownership_source": "delegated",
            "input_version": input_version,
            "status": "pending_dispatch",
            "artifact_refs": [],
        }
    )
    for index, claim in enumerate(claims, start=1):
        value["claims"].append(
            {
                "claim_id": f"{attempt_id}:claim:{index}",
                "work_item_id": work_item_id,
                "attempt_id": attempt_id,
                "owner_id": worker_id,
                "scope": claim,
                "status": "active",
            }
        )
    value["external_effects"].append(
        {
            **identity,
            "status": "intent",
        }
    )
    return value, identity


def acknowledge_dispatch(
    snapshot: dict[str, object],
    *,
    effect_id: str,
    task_handle: str,
) -> tuple[dict[str, object], dict[str, str]]:
    value = deepcopy(snapshot)
    effect = _unique_record(
        value["external_effects"],
        key="effect_id",
        value=effect_id,
        missing_code="EFFECT_NOT_FOUND",
    )
    if effect.get("status") not in {"intent", "pending_creation", "pending_dispatch"}:
        raise TransitionError(
            "EFFECT_NOT_PENDING",
            "dispatch effect is not awaiting acknowledgement",
        )
    attempt = _unique_record(
        value["attempts"],
        key="attempt_id",
        value=str(effect["attempt_id"]),
        missing_code="ATTEMPT_NOT_FOUND",
    )
    work_item = _unique_record(
        value["work_items"],
        key="work_item_id",
        value=str(effect["work_item_id"]),
        missing_code="WORK_ITEM_NOT_FOUND",
    )
    effect["task_handle"] = task_handle
    effect["status"] = "acknowledged"
    attempt["task_handle"] = task_handle
    attempt["status"] = "running"
    work_item["state"] = "running"
    identity = dispatch_identity(
        goal_id=str(effect["goal_id"]),
        work_item_id=str(effect["work_item_id"]),
        attempt_id=str(effect["attempt_id"]),
        worker_id=str(effect["worker_id"]),
        task_handle=task_handle,
        input_version=str(effect["input_version"]),
        effect_id=effect_id,
    )
    return value, identity


def accept_handback(
    snapshot: dict[str, object],
    *,
    effect_id: str,
    outcome: str,
    candidate_identity: Optional[str],
    artifact_refs: list[str],
) -> tuple[dict[str, object], dict[str, str], str, str]:
    value = deepcopy(snapshot)
    effect = _unique_record(
        value["external_effects"],
        key="effect_id",
        value=effect_id,
        missing_code="EFFECT_NOT_FOUND",
    )
    if effect.get("status") != "acknowledged":
        raise TransitionError(
            "DISPATCH_NOT_ACKNOWLEDGED",
            "handback requires an acknowledged dispatch",
        )
    attempt = _unique_record(
        value["attempts"],
        key="attempt_id",
        value=str(effect["attempt_id"]),
        missing_code="ATTEMPT_NOT_FOUND",
    )
    work_item = _unique_record(
        value["work_items"],
        key="work_item_id",
        value=str(effect["work_item_id"]),
        missing_code="WORK_ITEM_NOT_FOUND",
    )
    if attempt.get("status") != "running":
        raise TransitionError(
            "ATTEMPT_NOT_RUNNING",
            "handback requires one running attempt",
        )
    if outcome == "completed":
        if (
            not isinstance(candidate_identity, str)
            or not candidate_identity.strip()
        ):
            raise TransitionError(
                "CANDIDATE_IDENTITY_MISSING",
                "completed handback requires one candidate identity",
            )
        if (
            not artifact_refs
            or any(
                not isinstance(item, str) or not item.strip()
                for item in artifact_refs
            )
        ):
            raise TransitionError(
                "ARTIFACT_MISSING",
                "completed handback requires at least one artifact reference",
            )
        attempt["status"] = "returned"
        work_item["state"] = "returned"
        work_item["candidate_identity"] = candidate_identity
        attempt["artifact_refs"] = artifact_refs
        event_type = "worker-handback-accepted"
        next_action = "work-accept"
    else:
        attempt["status"] = "failed"
        work_item["state"] = "failed"
        event_type = "worker-handback-failed"
        next_action = "retry-or-block"
    identity = dispatch_identity(
        goal_id=str(effect["goal_id"]),
        work_item_id=str(effect["work_item_id"]),
        attempt_id=str(effect["attempt_id"]),
        worker_id=str(effect["worker_id"]),
        task_handle=str(effect["task_handle"]),
        input_version=str(effect["input_version"]),
        effect_id=effect_id,
    )
    if candidate_identity:
        identity["candidate_identity"] = candidate_identity
    continuation_scan = value.get("continuation_scan")
    if isinstance(continuation_scan, dict):
        continuation_scan["stale"] = True
    return value, identity, event_type, next_action


def accept_work(
    snapshot: dict[str, object],
    *,
    coordinator_id: str,
    effect_id: str,
    verification: list[str],
    review_decision: str,
    reviewer_surface: Optional[str],
) -> tuple[dict[str, object], dict[str, str]]:
    value = deepcopy(snapshot)
    if not verification or any(
        not isinstance(item, str) or not item.strip()
        for item in verification
    ):
        raise TransitionError(
            "VERIFICATION_REQUIRED",
            "work acceptance requires non-empty verification evidence",
        )
    effect = _unique_record(
        value["external_effects"],
        key="effect_id",
        value=effect_id,
        missing_code="EFFECT_NOT_FOUND",
    )
    if effect.get("status") != "acknowledged":
        raise TransitionError(
            "DISPATCH_NOT_ACKNOWLEDGED",
            "work acceptance requires an acknowledged dispatch",
        )
    selected_attempt = _unique_record(
        value["attempts"],
        key="attempt_id",
        value=str(effect["attempt_id"]),
        missing_code="ATTEMPT_NOT_FOUND",
    )
    try:
        work_item, attempt, paired_effect = validate_work_identity(
            value,
            work_item_id=str(selected_attempt.get("work_item_id")),
            work_status="returned",
            attempt_status="returned",
            claim_status="active",
        )
    except TransitionError as error:
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            f"work acceptance identity chain is invalid: {error.message}",
        ) from error
    if paired_effect.get("effect_id") != effect_id:
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            "work acceptance effect does not match the returned attempt",
        )
    candidate_identity = work_item.get("candidate_identity")
    if not isinstance(candidate_identity, str) or not candidate_identity:
        raise TransitionError(
            "CANDIDATE_IDENTITY_MISSING",
            "returned work item has no candidate identity",
        )
    if value["pending_reconciliation"]:
        raise TransitionError(
            "RECONCILIATION_REQUIRED",
            "work acceptance requires no pending reconciliation",
        )
    artifact_refs = attempt.get("artifact_refs")
    if (
        not isinstance(artifact_refs, list)
        or not artifact_refs
        or any(not isinstance(item, str) or not item.strip() for item in artifact_refs)
    ):
        raise TransitionError(
            "ARTIFACT_MISSING",
            "goal completion requires at least one artifact reference",
        )
    goal_contract = value["goal_contract"]
    if not isinstance(goal_contract, dict):
        raise TransitionError("INVALID_GOAL_CONTRACT", "goal contract is invalid")
    review_policy = goal_contract.get("review_policy")
    review_record: Optional[dict[str, object]] = None
    if review_policy == "not-required":
        if review_decision != "not-required" or reviewer_surface is not None:
            raise TransitionError(
                "REVIEW_POLICY_MISMATCH",
                "not-required review policy cannot record an approval",
            )
    elif review_policy == "coordinator":
        if review_decision != "approved" or reviewer_surface != "coordinator":
            raise TransitionError(
                "REVIEW_POLICY_MISMATCH",
                "coordinator review requires an approved coordinator decision",
            )
        if (
            attempt.get("worker_id") == coordinator_id
            or attempt.get("surface") == "current"
        ):
            raise TransitionError(
                "AUTHOR_SEPARATION_REQUIRED",
                "the candidate author cannot perform coordinator review",
            )
        review_record = {
            "work_item_id": work_item["work_item_id"],
            "candidate_identity": candidate_identity,
            "reviewer_surface": reviewer_surface,
            "reviewed_candidate_identity": candidate_identity,
            "review_decision": "approved",
            "review_evidence": verification,
            "worker_id": attempt["worker_id"],
        }
    elif review_policy == "independent":
        raise TransitionError(
            "SEMANTIC_REVIEW_POLICY_UNSUPPORTED",
            "independent review requires the advanced raw path until a "
            "candidate-bound semantic review transition exists",
        )
    else:
        raise TransitionError(
            "REVIEW_POLICY_MISSING",
            "goal contract has no resolved review policy",
        )

    work_item["state"] = "accepted"
    work_item["review_gate_status"] = (
        "not-required" if review_policy == "not-required" else "satisfied"
    )
    attempt["status"] = "completed"
    for claim in value["claims"]:
        if (
            isinstance(claim, dict)
            and claim.get("attempt_id") == attempt.get("attempt_id")
            and claim.get("status") == "active"
        ):
            claim["status"] = "released"
    for artifact_ref in artifact_refs:
        value["artifacts"].append(
            {
                "artifact_ref": artifact_ref,
                "candidate_identity": candidate_identity,
                "verification": verification,
            }
        )
    if review_record is not None:
        value["reviews"].append(review_record)
    continuation_scan = value.get("continuation_scan")
    if isinstance(continuation_scan, dict):
        continuation_scan["stale"] = True
    identity = dispatch_identity(
        goal_id=str(effect["goal_id"]),
        work_item_id=str(effect["work_item_id"]),
        attempt_id=str(effect["attempt_id"]),
        worker_id=str(effect["worker_id"]),
        task_handle=str(effect["task_handle"]),
        input_version=str(effect["input_version"]),
        effect_id=effect_id,
    )
    identity["candidate_identity"] = candidate_identity
    return value, identity


def complete_goal(
    snapshot: dict[str, object],
) -> tuple[dict[str, object], dict[str, str]]:
    value = deepcopy(snapshot)
    if value.get("goal_status") != "running":
        raise TransitionError("GOAL_NOT_RUNNING", "goal is not running")
    if value.get("pending_reconciliation"):
        raise TransitionError(
            "RECONCILIATION_REQUIRED",
            "goal completion requires no pending reconciliation",
        )
    work_items = value.get("work_items")
    attempts = value.get("attempts")
    effects = value.get("external_effects")
    claims = value.get("claims")
    if not isinstance(work_items, list) or not work_items:
        raise TransitionError(
            "GOAL_WORK_MISSING",
            "goal completion requires at least one accepted work item",
        )
    if any(
        not isinstance(item, dict)
        or item.get("state") not in {"accepted", "superseded"}
        for item in work_items
    ) or not any(
        isinstance(item, dict) and item.get("state") == "accepted"
        for item in work_items
    ):
        raise TransitionError(
            "GOAL_WORK_REMAINS",
            "all goal work must be accepted or superseded",
        )
    if not isinstance(attempts, list) or any(
        not isinstance(item, dict)
        or item.get("status") not in {"completed", "failed", "superseded"}
        for item in attempts
    ):
        raise TransitionError(
            "GOAL_WORK_REMAINS",
            "all attempts must be terminal",
        )
    attempt_ids = {
        str(item.get("attempt_id"))
        for item in attempts
        if isinstance(item, dict) and item.get("attempt_id")
    }
    work_item_ids = {
        str(item.get("work_item_id"))
        for item in work_items
        if isinstance(item, dict) and item.get("work_item_id")
    }
    if not isinstance(effects, list) or any(
        not isinstance(item, dict)
        or item.get("status") != "acknowledged"
        or str(item.get("attempt_id")) not in attempt_ids
        or str(item.get("work_item_id")) not in work_item_ids
        for item in effects
    ) or len(
        {
            str(item.get("attempt_id"))
            for item in effects
            if isinstance(item, dict)
        }
    ) != len(effects):
        raise TransitionError(
            "GOAL_EFFECT_REMAINS",
            "all external effects must remain acknowledged",
        )
    if not isinstance(claims, list) or any(
        not isinstance(item, dict)
        or item.get("status") != "released"
        or str(item.get("attempt_id")) not in attempt_ids
        or str(item.get("work_item_id")) not in work_item_ids
        for item in claims
    ):
        raise TransitionError(
            "GOAL_CLAIM_REMAINS",
            "all claims must be released",
        )
    validated_attempt_ids: set[str] = set()
    for item in work_items:
        if not isinstance(item, dict) or item.get("state") != "accepted":
            continue
        _, attempt, _ = validate_work_identity(
            value,
            work_item_id=str(item.get("work_item_id")),
            work_status="accepted",
            attempt_status="completed",
            claim_status="released",
        )
        validated_attempt_ids.add(str(attempt.get("attempt_id")))
    completed_attempt_ids = {
        str(item.get("attempt_id"))
        for item in attempts
        if isinstance(item, dict) and item.get("status") == "completed"
    }
    if validated_attempt_ids != completed_attempt_ids:
        raise TransitionError(
            "WORK_IDENTITY_MISMATCH",
            "completed attempts do not match accepted work items",
        )
    continuation_scan = value.get("continuation_scan")
    if (
        not isinstance(continuation_scan, dict)
        or continuation_scan.get("stale") is not False
    ):
        raise TransitionError(
            "CONTINUATION_SCAN_REQUIRED",
            "goal completion requires one fresh continuation scan",
        )
    completion_gaps = value.get("completion_gaps")
    if not isinstance(completion_gaps, list):
        raise TransitionError(
            "INVALID_CONTINUATION_STATE",
            "completion_gaps must be a list",
        )
    if completion_gaps:
        raise TransitionError(
            "CONTINUATION_WORK_REMAINS",
            "goal completion requires an empty completion gap set",
        )
    if any(
        isinstance(cycle, dict) and cycle.get("status") == "open"
        for cycle in value.get("cycles", [])
    ):
        raise TransitionError(
            "CYCLE_WORK_REMAINS",
            "goal completion requires every cycle to be closed",
        )
    if any(
        isinstance(decision, dict) and decision.get("status") == "pending"
        for decision in value.get("pending_decisions", [])
    ):
        raise TransitionError(
            "DECISION_REQUIRED",
            "goal completion requires every decision to be resolved",
        )
    goal_contract = value.get("goal_contract")
    goal_id = (
        str(goal_contract.get("goal_id"))
        if isinstance(goal_contract, dict)
        else ""
    )
    value["goal_status"] = "complete"
    execution_lease = value.get("execution_lease")
    if isinstance(execution_lease, dict):
        execution_lease["runtime_status"] = "completed"
    return value, {"goal_id": goal_id}
