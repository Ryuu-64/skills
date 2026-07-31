from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from typing import Optional


UNKNOWN = "unknown"
DECISION_CLASSES = {
    "delivery-human-gated",
    "product-impacting",
}
CYCLE_TERMINAL_STATES = {
    "progressed",
    "waiting",
    "blocked",
    "needs_user",
    "superseded",
    "completed",
}
LEASE_STATUSES = {
    "active",
    "exhausted",
    "expired",
    "revoked",
    "completed",
}
BUDGET_KEYS = {
    "max_cycles",
    "max_total_workers",
    "max_active_workers",
    "max_total_attempts",
    "max_attempts_per_work_item",
    "max_review_attempts",
    "max_wall_time_seconds",
    "max_requests",
    "max_total_tokens",
}
SCOPE_KEYS = {
    "schema_version",
    "kind",
    "scope_id",
    "scope_kind",
    "engineering_root",
    "module_root",
    "parent_scope_id",
    "allowed_paths",
    "external_dependencies",
    "scope_version",
}
LEASE_KEYS = {
    "schema_version",
    "kind",
    "lease_id",
    "goal_id",
    "scope_ref",
    "requirement_ref",
    "baseline_ref",
    "expires_at",
    "budget",
    "allowed_effects",
    "forbidden_effects",
    "stop_conditions",
    "status",
}
PROGRESS_DELTA_KEYS = {
    "new_candidate_identities",
    "new_evidence_ids",
    "new_decision_ids",
    "closed_risk_ids",
    "terminal_work_item_ids",
    "new_executable_unblock_paths",
}


class BoundedExecutionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def canonical_json(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def contract_digest(value: object) -> str:
    digest = hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _required_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BoundedExecutionError(
            "INVALID_EXECUTION_CONTRACT",
            f"{field} must be a non-empty string",
        )
    return value


def _text_list(value: object, field: str, *, allow_empty: bool = False) -> list[str]:
    if (
        not isinstance(value, list)
        or (not allow_empty and not value)
        or any(not isinstance(item, str) or not item.strip() for item in value)
    ):
        qualifier = "a list of non-empty strings"
        if not allow_empty:
            qualifier = "a non-empty list of non-empty strings"
        raise BoundedExecutionError(
            "INVALID_EXECUTION_CONTRACT",
            f"{field} must be {qualifier}",
        )
    return list(value)


def parse_absolute_time(value: object, field: str = "expires_at") -> float:
    text = _required_text(value, field)
    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as error:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_CONTRACT",
            f"{field} must be an ISO-8601 absolute timestamp",
        ) from error
    if parsed.tzinfo is None:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_CONTRACT",
            f"{field} must include a timezone",
        )
    return parsed.astimezone(timezone.utc).timestamp()


def validate_scope_contract(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != SCOPE_KEYS:
        raise BoundedExecutionError(
            "INVALID_SCOPE_CONTRACT",
            "scope contract must use the exact schema-version-1 fields",
        )
    if value.get("schema_version") != 1 or value.get("kind") != "product_scope":
        raise BoundedExecutionError(
            "INVALID_SCOPE_CONTRACT",
            "scope contract must be schema 1 kind product_scope",
        )
    _required_text(value.get("scope_id"), "scope_id")
    _required_text(value.get("engineering_root"), "engineering_root")
    _required_text(value.get("scope_version"), "scope_version")
    scope_kind = value.get("scope_kind")
    if scope_kind not in {"engineering", "module"}:
        raise BoundedExecutionError(
            "INVALID_SCOPE_CONTRACT",
            "scope_kind must be engineering or module",
        )
    allowed_paths = _text_list(
        value.get("allowed_paths"),
        "allowed_paths",
        allow_empty=scope_kind == "engineering",
    )
    module_root = value.get("module_root")
    parent_scope_id = value.get("parent_scope_id")
    if scope_kind == "engineering":
        if module_root is not None or parent_scope_id is not None:
            raise BoundedExecutionError(
                "INVALID_SCOPE_CONTRACT",
                "engineering scope requires null module and parent identities",
            )
    else:
        _required_text(module_root, "module_root")
        _required_text(parent_scope_id, "parent_scope_id")
        if not allowed_paths:
            raise BoundedExecutionError(
                "INVALID_SCOPE_CONTRACT",
                "module scope requires at least one allowed path",
            )
    dependencies = value.get("external_dependencies")
    if not isinstance(dependencies, list):
        raise BoundedExecutionError(
            "INVALID_SCOPE_CONTRACT",
            "external_dependencies must be a list",
        )
    for dependency in dependencies:
        if (
            not isinstance(dependency, dict)
            or set(dependency) != {"identity", "access"}
            or dependency.get("access") != "read-only"
        ):
            raise BoundedExecutionError(
                "INVALID_SCOPE_CONTRACT",
                "external dependencies must be exact read-only identities",
            )
        _required_text(dependency.get("identity"), "external dependency identity")
    return deepcopy(value)


def validate_requirement_ref(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != {
        "requirement_id",
        "revision",
        "payload_digest",
    }:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_CONTRACT",
            "requirement_ref must use the exact three-field schema",
        )
    _required_text(value.get("requirement_id"), "requirement_id")
    revision = value.get("revision")
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_CONTRACT",
            "requirement revision must be positive",
        )
    _required_text(value.get("payload_digest"), "requirement payload_digest")
    return deepcopy(value)


def validate_execution_lease(
    value: object,
    *,
    goal_id: str,
    scope_contract: dict[str, object],
    requirement_ref: dict[str, object],
) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != LEASE_KEYS:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_LEASE",
            "execution lease must use the exact schema-version-1 fields",
        )
    if value.get("schema_version") != 1 or value.get("kind") != "execution_lease":
        raise BoundedExecutionError(
            "INVALID_EXECUTION_LEASE",
            "execution lease must be schema 1 kind execution_lease",
        )
    _required_text(value.get("lease_id"), "lease_id")
    if value.get("goal_id") != goal_id:
        raise BoundedExecutionError(
            "EXECUTION_LEASE_IDENTITY_MISMATCH",
            "execution lease goal_id does not match the Delivery goal",
        )
    scope_ref = value.get("scope_ref")
    if not isinstance(scope_ref, dict) or set(scope_ref) != {
        "scope_id",
        "scope_version",
        "contract_digest",
    }:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_LEASE",
            "scope_ref must use the exact three-field schema",
        )
    expected_scope_ref = {
        "scope_id": scope_contract["scope_id"],
        "scope_version": scope_contract["scope_version"],
        "contract_digest": contract_digest(scope_contract),
    }
    if scope_ref != expected_scope_ref:
        raise BoundedExecutionError(
            "EXECUTION_LEASE_IDENTITY_MISMATCH",
            "execution lease scope_ref does not match the scope contract",
        )
    if validate_requirement_ref(value.get("requirement_ref")) != requirement_ref:
        raise BoundedExecutionError(
            "EXECUTION_LEASE_IDENTITY_MISMATCH",
            "execution lease requirement_ref does not match the accepted requirement",
        )
    _required_text(value.get("baseline_ref"), "baseline_ref")
    parse_absolute_time(value.get("expires_at"))
    budget = value.get("budget")
    if not isinstance(budget, dict) or set(budget) != BUDGET_KEYS:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_LEASE",
            "execution lease budget keys mismatch",
        )
    for key in sorted(BUDGET_KEYS - {"max_requests", "max_total_tokens"}):
        item = budget.get(key)
        if not isinstance(item, int) or isinstance(item, bool) or item < 1:
            raise BoundedExecutionError(
                "INVALID_EXECUTION_LEASE",
                f"budget.{key} must be a positive integer",
            )
    for key in ("max_requests", "max_total_tokens"):
        item = budget.get(key)
        if item is not None and (
            not isinstance(item, int) or isinstance(item, bool) or item < 1
        ):
            raise BoundedExecutionError(
                "INVALID_EXECUTION_LEASE",
                f"budget.{key} must be a positive integer or null",
            )
    if budget["max_active_workers"] > budget["max_total_workers"]:
        raise BoundedExecutionError(
            "INVALID_EXECUTION_LEASE",
            "max_active_workers cannot exceed max_total_workers",
        )
    allowed_effects = _text_list(value.get("allowed_effects"), "allowed_effects")
    forbidden_effects = _text_list(
        value.get("forbidden_effects"),
        "forbidden_effects",
        allow_empty=True,
    )
    if set(allowed_effects).intersection(forbidden_effects):
        raise BoundedExecutionError(
            "INVALID_EXECUTION_LEASE",
            "allowed_effects and forbidden_effects must not overlap",
        )
    _text_list(value.get("stop_conditions"), "stop_conditions")
    if value.get("status") != "active":
        raise BoundedExecutionError(
            "INVALID_EXECUTION_LEASE",
            "a new execution lease must start active",
        )
    return deepcopy(value)


def new_execution_runtime(
    contract: dict[str, object],
    *,
    now: float,
) -> dict[str, object]:
    return {
        "contract": deepcopy(contract),
        "runtime_status": "active",
        "started_at": now,
        "revoked_reason": None,
    }


def legacy_bounded_fields() -> dict[str, object]:
    return {
        "scope_contract": None,
        "accepted_requirement_ref": None,
        "execution_lease": None,
        "cycles": [],
        "usage_records": [],
        "pending_decisions": [],
        "cancellation_intents": [],
    }


def migrate_legacy_snapshot(value: dict[str, object]) -> dict[str, object]:
    migrated = deepcopy(value)
    migrated["schema_version"] = 3
    for key, item in legacy_bounded_fields().items():
        migrated.setdefault(key, item)
    topology = migrated.get("topology")
    if isinstance(topology, dict):
        topology["dispatch_frozen"] = True
    pending = migrated.get("pending_reconciliation")
    if isinstance(pending, list) and not any(
        isinstance(item, dict)
        and item.get("reason") == "execution-lease-required"
        for item in pending
    ):
        pending.append(
            {
                "reconciliation_id": "migration:execution-lease-required",
                "reason": "execution-lease-required",
            }
        )
    return migrated


def validate_bounded_snapshot(value: dict[str, object]) -> None:
    scope_contract = value.get("scope_contract")
    requirement_ref = value.get("accepted_requirement_ref")
    execution_lease = value.get("execution_lease")
    if all(item is None for item in (scope_contract, requirement_ref, execution_lease)):
        topology = value.get("topology")
        pending = value.get("pending_reconciliation")
        if (
            not isinstance(topology, dict)
            or topology.get("dispatch_frozen") is not True
            or not isinstance(pending, list)
            or not any(
                isinstance(item, dict)
                and item.get("reason") == "execution-lease-required"
                for item in pending
            )
        ):
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                "legacy state without a lease must remain frozen for reconciliation",
            )
    elif any(item is None for item in (scope_contract, requirement_ref, execution_lease)):
        raise BoundedExecutionError(
            "INVALID_BOUNDED_STATE",
            "scope, requirement, and execution lease must be present together",
        )
    else:
        validated_scope = validate_scope_contract(scope_contract)
        validated_requirement = validate_requirement_ref(requirement_ref)
        if (
            not isinstance(execution_lease, dict)
            or set(execution_lease) != {
                "contract",
                "runtime_status",
                "started_at",
                "revoked_reason",
            }
        ):
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                "execution_lease runtime wrapper keys mismatch",
            )
        goal_contract = value.get("goal_contract")
        goal_id = (
            goal_contract.get("goal_id")
            if isinstance(goal_contract, dict)
            else None
        )
        _required_text(goal_id, "goal_contract.goal_id")
        validate_execution_lease(
            execution_lease.get("contract"),
            goal_id=str(goal_id),
            scope_contract=validated_scope,
            requirement_ref=validated_requirement,
        )
        if execution_lease.get("runtime_status") not in LEASE_STATUSES:
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                "execution lease runtime status is unsupported",
            )
        if not isinstance(execution_lease.get("started_at"), (int, float)):
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                "execution lease started_at must be numeric",
            )
        revoked_reason = execution_lease.get("revoked_reason")
        if revoked_reason is not None:
            _required_text(revoked_reason, "execution lease revoked_reason")
    for key in (
        "cycles",
        "usage_records",
        "pending_decisions",
        "cancellation_intents",
    ):
        if not isinstance(value.get(key), list):
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                f"{key} must be a list",
            )
    cycle_ids: set[str] = set()
    for cycle in value["cycles"]:
        if not isinstance(cycle, dict):
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                "cycle records must be objects",
            )
        cycle_id = _required_text(cycle.get("cycle_id"), "cycle_id")
        if cycle_id in cycle_ids:
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                f"duplicate cycle_id={cycle_id}",
            )
        cycle_ids.add(cycle_id)
        status = cycle.get("status")
        if status != "open" and status not in CYCLE_TERMINAL_STATES:
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                f"unsupported cycle status {status}",
            )
    usage_ids: set[str] = set()
    for record in value["usage_records"]:
        if not isinstance(record, dict):
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                "usage records must be objects",
            )
        usage_id = _required_text(record.get("usage_id"), "usage_id")
        if usage_id in usage_ids:
            raise BoundedExecutionError(
                "INVALID_BOUNDED_STATE",
                f"duplicate usage_id={usage_id}",
            )
        usage_ids.add(usage_id)


def _runtime(value: dict[str, object]) -> tuple[dict[str, object], dict[str, object]]:
    wrapper = value.get("execution_lease")
    if not isinstance(wrapper, dict):
        raise BoundedExecutionError(
            "EXECUTION_LEASE_REQUIRED",
            "an exact execution lease is required",
        )
    contract = wrapper.get("contract")
    if not isinstance(contract, dict):
        raise BoundedExecutionError(
            "EXECUTION_LEASE_REQUIRED",
            "execution lease contract is missing",
        )
    return wrapper, contract


def _active_attempts(value: dict[str, object]) -> list[dict[str, object]]:
    return [
        item
        for item in value.get("attempts", [])
        if isinstance(item, dict)
        and item.get("status") in {"pending_dispatch", "running", "returned"}
    ]


def _known_usage_total(value: dict[str, object], field: str) -> tuple[int, bool]:
    total = 0
    unknown = False
    for record in value.get("usage_records", []):
        if not isinstance(record, dict):
            continue
        item = record.get(field, UNKNOWN)
        if item == UNKNOWN:
            unknown = True
        elif isinstance(item, int) and not isinstance(item, bool) and item >= 0:
            total += item
        else:
            raise BoundedExecutionError(
                "INVALID_USAGE_RECORD",
                f"usage field {field} is invalid",
            )
    return total, unknown


def _open_reservations(value: dict[str, object], field: str) -> int:
    settled_attempt_ids = {
        str(record.get("attempt_id"))
        for record in value.get("usage_records", [])
        if isinstance(record, dict) and record.get("attempt_id")
    }
    return sum(
        int(reservation.get(field, 0))
        for cycle in value.get("cycles", [])
        if isinstance(cycle, dict) and cycle.get("status") == "open"
        for reservation in cycle.get("reservations", [])
        if isinstance(reservation, dict)
        and reservation.get("attempt_id") not in settled_attempt_ids
    )


def _decision_blocks(
    value: dict[str, object],
    *,
    work_item_id: str,
) -> bool:
    return any(
        isinstance(decision, dict)
        and decision.get("status") == "pending"
        and work_item_id in decision.get("affected_work_item_ids", [])
        for decision in value.get("pending_decisions", [])
    )


def _resolved_decision_authorizes(
    value: dict[str, object],
    *,
    work_item_id: str,
    effect_class: str,
) -> bool:
    return any(
        isinstance(decision, dict)
        and decision.get("status") == "resolved"
        and work_item_id in decision.get("affected_work_item_ids", [])
        and effect_class == decision.get("authorized_effect")
        for decision in value.get("pending_decisions", [])
    )


def assert_dispatch_budget(
    value: dict[str, object],
    *,
    now: float,
    cycle_id: str,
    work_item_id: str,
    worker_id: str,
    role: str,
    effect_class: str,
    request_reservation: int,
    token_reservation: Optional[int],
) -> None:
    validate_bounded_snapshot(value)
    if value.get("goal_status") != "running":
        raise BoundedExecutionError(
            "GOAL_NOT_RUNNING",
            "goal_status must be running before dispatch",
        )
    topology = value.get("topology")
    if not isinstance(topology, dict) or topology.get("dispatch_frozen") is not False:
        raise BoundedExecutionError(
            "DISPATCH_FROZEN",
            "dispatch remains frozen until reconciliation is complete",
        )
    if value.get("pending_reconciliation"):
        raise BoundedExecutionError(
            "RECONCILIATION_REQUIRED",
            "pending reconciliation must be empty before dispatch",
        )
    wrapper, contract = _runtime(value)
    if wrapper.get("runtime_status") != "active":
        raise BoundedExecutionError(
            "EXECUTION_LEASE_INACTIVE",
            "execution lease is not active",
        )
    if parse_absolute_time(contract.get("expires_at")) <= now:
        wrapper["runtime_status"] = "expired"
        raise BoundedExecutionError(
            "EXECUTION_LEASE_EXPIRED",
            "execution lease has expired",
        )
    if now - float(wrapper["started_at"]) >= int(
        contract["budget"]["max_wall_time_seconds"]
    ):
        wrapper["runtime_status"] = "exhausted"
        raise BoundedExecutionError(
            "EXECUTION_BUDGET_EXHAUSTED",
            "execution lease wall-time budget is exhausted",
        )
    if _decision_blocks(
        value,
        work_item_id=work_item_id,
    ):
        raise BoundedExecutionError(
            "DECISION_REQUIRED",
            "an unresolved decision freezes this work or effect",
        )
    decision_authorized = _resolved_decision_authorizes(
        value,
        work_item_id=work_item_id,
        effect_class=effect_class,
    )
    if effect_class in contract["forbidden_effects"] and not decision_authorized:
        raise BoundedExecutionError(
            "EFFECT_FORBIDDEN",
            "effect class requires another decision",
        )
    if effect_class not in contract["allowed_effects"] and not decision_authorized:
        raise BoundedExecutionError(
            "EFFECT_NOT_AUTHORIZED",
            "effect class is not authorized by the execution lease",
        )
    budget = contract["budget"]
    attempts = [
        item for item in value.get("attempts", []) if isinstance(item, dict)
    ]
    if len(attempts) + 1 > budget["max_total_attempts"]:
        raise BoundedExecutionError(
            "EXECUTION_BUDGET_EXHAUSTED",
            "total attempt budget is exhausted",
        )
    item_attempts = [
        item for item in attempts if item.get("work_item_id") == work_item_id
    ]
    if len(item_attempts) + 1 > budget["max_attempts_per_work_item"]:
        raise BoundedExecutionError(
            "EXECUTION_BUDGET_EXHAUSTED",
            "work-item attempt budget is exhausted",
        )
    workers = {
        str(item.get("worker_id"))
        for item in attempts
        if item.get("worker_id")
    }
    if worker_id not in workers and len(workers) + 1 > budget["max_total_workers"]:
        raise BoundedExecutionError(
            "EXECUTION_BUDGET_EXHAUSTED",
            "total worker budget is exhausted",
        )
    active = _active_attempts(value)
    if len(active) + 1 > budget["max_active_workers"]:
        raise BoundedExecutionError(
            "EXECUTION_BUDGET_EXHAUSTED",
            "active worker budget is exhausted",
        )
    review_attempts = sum(item.get("role_owner") == "reviewer" for item in attempts)
    if role == "reviewer" and review_attempts + 1 > budget["max_review_attempts"]:
        raise BoundedExecutionError(
            "EXECUTION_BUDGET_EXHAUSTED",
            "review attempt budget is exhausted",
        )
    cycles = [
        item for item in value.get("cycles", []) if isinstance(item, dict)
    ]
    matching_cycles = [item for item in cycles if item.get("cycle_id") == cycle_id]
    if len(matching_cycles) > 1:
        raise BoundedExecutionError(
            "INVALID_BOUNDED_STATE",
            "cycle identity is duplicated",
        )
    if matching_cycles and matching_cycles[0].get("status") != "open":
        raise BoundedExecutionError(
            "CYCLE_CLOSED",
            "dispatch cannot reserve against a closed cycle",
        )
    if not matching_cycles:
        if any(item.get("status") == "open" for item in cycles):
            raise BoundedExecutionError(
                "CYCLE_ALREADY_OPEN",
                "close the current cycle before opening another",
            )
        if len(cycles) + 1 > budget["max_cycles"]:
            raise BoundedExecutionError(
                "EXECUTION_BUDGET_EXHAUSTED",
                "cycle budget is exhausted",
            )
    if not isinstance(request_reservation, int) or request_reservation < 1:
        raise BoundedExecutionError(
            "INVALID_BUDGET_RESERVATION",
            "request reservation must be positive",
        )
    used_requests, requests_unknown = _known_usage_total(value, "request_count")
    if budget["max_requests"] is not None:
        if requests_unknown:
            raise BoundedExecutionError(
                "USAGE_UNKNOWN",
                "request usage is unknown; request-capped continuation is unsafe",
            )
        if (
            used_requests
            + _open_reservations(value, "request_count")
            + request_reservation
            > budget["max_requests"]
        ):
            raise BoundedExecutionError(
                "EXECUTION_BUDGET_EXHAUSTED",
                "request budget is exhausted",
            )
    used_tokens, tokens_unknown = _known_usage_total(value, "total_tokens")
    if budget["max_total_tokens"] is not None:
        if tokens_unknown:
            raise BoundedExecutionError(
                "USAGE_UNKNOWN",
                "token usage is unknown; token-capped continuation is unsafe",
            )
        if token_reservation is None or token_reservation < 1:
            raise BoundedExecutionError(
                "INVALID_BUDGET_RESERVATION",
                "token-capped leases require a positive token reservation",
            )
        if (
            used_tokens
            + _open_reservations(value, "total_tokens")
            + token_reservation
            > budget["max_total_tokens"]
        ):
            raise BoundedExecutionError(
                "EXECUTION_BUDGET_EXHAUSTED",
                "token budget is exhausted",
            )


def record_dispatch_reservation(
    value: dict[str, object],
    *,
    now: float,
    cycle_id: str,
    attempt_id: str,
    effect_id: str,
    effect_class: str,
    request_reservation: int,
    token_reservation: Optional[int],
    requested_model: str,
    requested_reasoning_effort: str,
) -> None:
    cycles = value["cycles"]
    cycle = next(
        (
            item
            for item in cycles
            if isinstance(item, dict) and item.get("cycle_id") == cycle_id
        ),
        None,
    )
    if cycle is None:
        wrapper, contract = _runtime(value)
        cycle = {
            "cycle_id": cycle_id,
            "lease_id": contract["lease_id"],
            "status": "open",
            "opened_at": now,
            "closed_at": None,
            "baseline_ref": contract["baseline_ref"],
            "reservations": [],
            "usage_record_ids": [],
            "progress_delta": None,
            "remaining_budget": None,
            "next_action": None,
        }
        cycles.append(cycle)
    reservation = {
        "attempt_id": attempt_id,
        "effect_id": effect_id,
        "effect_class": effect_class,
        "request_count": request_reservation,
        "total_tokens": token_reservation or 0,
    }
    cycle["reservations"].append(reservation)
    attempt = next(
        item
        for item in value["attempts"]
        if isinstance(item, dict) and item.get("attempt_id") == attempt_id
    )
    attempt["cycle_id"] = cycle_id
    attempt["effect_class"] = effect_class
    attempt["budget_reservation"] = deepcopy(reservation)
    attempt["requested_model"] = requested_model
    attempt["requested_reasoning_effort"] = requested_reasoning_effort
    effect = next(
        item
        for item in value["external_effects"]
        if isinstance(item, dict) and item.get("effect_id") == effect_id
    )
    effect["cycle_id"] = cycle_id
    effect["effect_class"] = effect_class


def usage_input(value: object) -> dict[str, object]:
    keys = {
        "run_id",
        "request_id",
        "effective_model",
        "effective_reasoning_effort",
        "input_tokens",
        "cached_tokens",
        "output_tokens",
        "reasoning_tokens",
        "total_tokens",
        "reported_cost_amount",
        "reported_cost_currency",
        "cost_source",
        "wall_time_seconds",
    }
    if not isinstance(value, dict) or set(value) != keys:
        raise BoundedExecutionError(
            "INVALID_USAGE_RECORD",
            "usage input keys mismatch",
        )
    for key in ("run_id", "request_id"):
        item = value.get(key)
        if item != UNKNOWN:
            _required_text(item, key)
    for key in ("effective_model", "effective_reasoning_effort"):
        item = value.get(key)
        if item != UNKNOWN:
            _required_text(item, key)
    for key in (
        "input_tokens",
        "cached_tokens",
        "output_tokens",
        "reasoning_tokens",
        "total_tokens",
    ):
        item = value.get(key)
        if item != UNKNOWN and (
            not isinstance(item, int) or isinstance(item, bool) or item < 0
        ):
            raise BoundedExecutionError(
                "INVALID_USAGE_RECORD",
                f"{key} must be a non-negative integer or unknown",
            )
    token_parts = [
        value[key]
        for key in ("input_tokens", "output_tokens", "reasoning_tokens")
    ]
    if all(isinstance(item, int) for item in token_parts):
        if value["total_tokens"] != sum(token_parts):
            raise BoundedExecutionError(
                "INVALID_USAGE_RECORD",
                "total_tokens does not equal the reported token components",
            )
    for key in (
        "reported_cost_amount",
        "reported_cost_currency",
        "cost_source",
    ):
        item = value.get(key)
        if item != UNKNOWN and not isinstance(item, (str, int, float)):
            raise BoundedExecutionError(
                "INVALID_USAGE_RECORD",
                f"{key} must be a scalar or unknown",
            )
    wall_time = value.get("wall_time_seconds")
    if wall_time != UNKNOWN and (
        not isinstance(wall_time, (int, float))
        or isinstance(wall_time, bool)
        or wall_time < 0
    ):
        raise BoundedExecutionError(
            "INVALID_USAGE_RECORD",
            "wall_time_seconds must be non-negative or unknown",
        )
    return deepcopy(value)


def unknown_usage() -> dict[str, object]:
    return {
        "run_id": UNKNOWN,
        "request_id": UNKNOWN,
        "effective_model": UNKNOWN,
        "effective_reasoning_effort": UNKNOWN,
        "input_tokens": UNKNOWN,
        "cached_tokens": UNKNOWN,
        "output_tokens": UNKNOWN,
        "reasoning_tokens": UNKNOWN,
        "total_tokens": UNKNOWN,
        "reported_cost_amount": UNKNOWN,
        "reported_cost_currency": UNKNOWN,
        "cost_source": UNKNOWN,
        "wall_time_seconds": UNKNOWN,
    }


def record_usage(
    value: dict[str, object],
    *,
    attempt_id: str,
    usage: Optional[dict[str, object]],
    usage_index: int,
) -> str:
    attempt = next(
        (
            item
            for item in value.get("attempts", [])
            if isinstance(item, dict) and item.get("attempt_id") == attempt_id
        ),
        None,
    )
    if attempt is None:
        raise BoundedExecutionError(
            "ATTEMPT_NOT_FOUND",
            "usage requires an exact attempt",
        )
    cycle_id = attempt.get("cycle_id")
    if not isinstance(cycle_id, str) or not cycle_id:
        raise BoundedExecutionError(
            "CYCLE_REQUIRED",
            "usage requires an attempt bound to a cycle",
        )
    raw = usage_input(usage) if usage is not None else unknown_usage()
    usage_identity = canonical_json(
        {
            "attempt_id": attempt_id,
            "run_id": raw["run_id"],
            "request_id": raw["request_id"],
            "usage_index": usage_index,
        }
    )
    usage_id = "usage:" + hashlib.sha256(
        usage_identity.encode("utf-8")
    ).hexdigest()[:24]
    if any(
        isinstance(item, dict) and item.get("usage_id") == usage_id
        for item in value.get("usage_records", [])
    ):
        raise BoundedExecutionError(
            "USAGE_ALREADY_RECORDED",
            "attempt usage is immutable and already recorded",
        )
    record = {
        "usage_id": usage_id,
        "goal_id": value["goal_contract"]["goal_id"],
        "lease_id": value["execution_lease"]["contract"]["lease_id"],
        "cycle_id": cycle_id,
        "work_item_id": attempt["work_item_id"],
        "attempt_id": attempt_id,
        "worker_id": attempt["worker_id"],
        "surface": attempt["surface"],
        "requested_model": attempt.get("requested_model", "host-default"),
        "requested_reasoning_effort": attempt.get(
            "requested_reasoning_effort",
            "host-default",
        ),
        "request_count": 1 if raw["request_id"] != UNKNOWN else UNKNOWN,
        **raw,
    }
    value["usage_records"].append(record)
    attempt.setdefault("usage_ids", []).append(usage_id)
    cycle = next(
        item
        for item in value["cycles"]
        if isinstance(item, dict) and item.get("cycle_id") == cycle_id
    )
    cycle["usage_record_ids"].append(usage_id)
    return usage_id


def remaining_budget(value: dict[str, object], *, now: float) -> dict[str, object]:
    wrapper, contract = _runtime(value)
    budget = contract["budget"]
    attempts = [
        item for item in value.get("attempts", []) if isinstance(item, dict)
    ]
    workers = {item.get("worker_id") for item in attempts if item.get("worker_id")}
    requests, requests_unknown = _known_usage_total(value, "request_count")
    tokens, tokens_unknown = _known_usage_total(value, "total_tokens")
    return {
        "cycles": max(0, budget["max_cycles"] - len(value.get("cycles", []))),
        "workers": max(0, budget["max_total_workers"] - len(workers)),
        "attempts": max(0, budget["max_total_attempts"] - len(attempts)),
        "review_attempts": max(
            0,
            budget["max_review_attempts"]
            - sum(item.get("role_owner") == "reviewer" for item in attempts),
        ),
        "wall_time_seconds": max(
            0,
            int(budget["max_wall_time_seconds"] - (now - float(wrapper["started_at"]))),
        ),
        "requests": (
            None
            if budget["max_requests"] is None
            else (
                UNKNOWN
                if requests_unknown
                else max(0, budget["max_requests"] - requests)
            )
        ),
        "total_tokens": (
            None
            if budget["max_total_tokens"] is None
            else (
                UNKNOWN
                if tokens_unknown
                else max(0, budget["max_total_tokens"] - tokens)
            )
        ),
    }


def close_cycle(
    value: dict[str, object],
    *,
    now: float,
    cycle_id: str,
    requested_state: str,
    progress_delta: dict[str, list[str]],
) -> tuple[str, str]:
    if requested_state not in CYCLE_TERMINAL_STATES:
        raise BoundedExecutionError(
            "INVALID_CYCLE_STATE",
            "cycle terminal state is unsupported",
        )
    if set(progress_delta) != PROGRESS_DELTA_KEYS or any(
        not isinstance(items, list)
        or any(not isinstance(item, str) or not item.strip() for item in items)
        for items in progress_delta.values()
    ):
        raise BoundedExecutionError(
            "INVALID_PROGRESS_DELTA",
            "progress delta keys or values are invalid",
        )
    cycle = next(
        (
            item
            for item in value.get("cycles", [])
            if isinstance(item, dict) and item.get("cycle_id") == cycle_id
        ),
        None,
    )
    if cycle is None or cycle.get("status") != "open":
        raise BoundedExecutionError(
            "CYCLE_NOT_OPEN",
            "cycle-close requires one exact open cycle",
        )
    cycle_attempt_ids = {
        reservation.get("attempt_id")
        for reservation in cycle.get("reservations", [])
        if isinstance(reservation, dict)
    }
    unfinished = [
        attempt
        for attempt in value.get("attempts", [])
        if isinstance(attempt, dict)
        and attempt.get("attempt_id") in cycle_attempt_ids
        and attempt.get("status") in {"pending_dispatch", "running", "returned"}
    ]
    if unfinished:
        raise BoundedExecutionError(
            "CYCLE_WORK_REMAINS",
            "cycle cannot close while an attempt is unfinished",
        )
    progressed = any(progress_delta.values())
    if requested_state == "progressed" and not progressed:
        raise BoundedExecutionError(
            "NO_PROGRESS",
            "a progressed cycle requires a material progress delta",
        )
    no_progress_count = int(value["budget"].get("no_progress_count", 0))
    no_progress_count = 0 if progressed else no_progress_count + 1
    value["budget"]["no_progress_count"] = no_progress_count
    for claim in value.get("claims", []):
        if (
            isinstance(claim, dict)
            and claim.get("attempt_id") in cycle_attempt_ids
            and claim.get("status") == "active"
        ):
            claim["status"] = "released"
    terminal_state = requested_state
    if no_progress_count >= 2:
        terminal_state = "blocked"
        value["goal_status"] = "blocked"
        next_action = "stop-no-progress"
    elif any(
        isinstance(item, dict) and item.get("status") == "pending"
        for item in value.get("pending_decisions", [])
    ):
        terminal_state = "needs_user"
        next_action = "resolve-decision"
    elif not progressed:
        next_action = "reframe"
    else:
        mapping = {
            "progressed": "continue",
            "waiting": "wait",
            "blocked": "stop",
            "needs_user": "resolve-decision",
            "superseded": "stop",
            "completed": "goal-complete",
        }
        next_action = mapping[terminal_state]
    remaining = remaining_budget(value, now=now)
    hard_exhausted = any(
        remaining[key] == 0
        for key in ("cycles", "attempts", "wall_time_seconds")
    ) or any(
        remaining[key] == 0
        for key in ("requests", "total_tokens")
        if remaining[key] is not None and remaining[key] != UNKNOWN
    )
    if hard_exhausted and next_action == "continue":
        wrapper, _ = _runtime(value)
        wrapper["runtime_status"] = "exhausted"
        next_action = "stop-budget-exhausted"
    cycle["status"] = terminal_state
    cycle["closed_at"] = now
    cycle["progress_delta"] = deepcopy(progress_delta)
    cycle["remaining_budget"] = remaining
    cycle["next_action"] = next_action
    return terminal_state, next_action


def open_decision(
    value: dict[str, object],
    *,
    decision_class: str,
    decision_key: str,
    revision: int,
    payload_digest: str,
    input_version: str,
    affected_work_item_ids: list[str],
    authorized_effect: str,
    options: list[str],
    now: float,
) -> tuple[dict[str, object], bool]:
    if decision_class not in DECISION_CLASSES:
        raise BoundedExecutionError(
            "INVALID_DECISION",
            "decision class must require a human or Product route",
        )
    for field, item in (
        ("decision_key", decision_key),
        ("payload_digest", payload_digest),
        ("input_version", input_version),
        ("authorized_effect", authorized_effect),
    ):
        _required_text(item, field)
    if revision < 1:
        raise BoundedExecutionError(
            "INVALID_DECISION",
            "decision revision must be positive",
        )
    _text_list(affected_work_item_ids, "affected_work_item_ids")
    _text_list(options, "options")
    identity_matches = [
        item
        for item in value.get("pending_decisions", [])
        if isinstance(item, dict)
        and item.get("decision_key") == decision_key
        and item.get("revision") == revision
    ]
    candidate = {
        "decision_class": decision_class,
        "decision_key": decision_key,
        "revision": revision,
        "payload_digest": payload_digest,
        "input_version": input_version,
        "affected_work_item_ids": list(affected_work_item_ids),
        "authorized_effect": authorized_effect,
        "options": list(options),
    }
    if identity_matches:
        existing = identity_matches[0]
        comparable = {key: existing.get(key) for key in candidate}
        if comparable != candidate:
            raise BoundedExecutionError(
                "DECISION_IDENTITY_MISMATCH",
                "decision identity is already bound to different content",
            )
        return existing, False
    prior = [
        item
        for item in value.get("pending_decisions", [])
        if isinstance(item, dict)
        and item.get("decision_key") == decision_key
        and item.get("status") == "pending"
    ]
    if prior and any(int(item.get("revision", 0)) >= revision for item in prior):
        raise BoundedExecutionError(
            "DECISION_REVISION_STALE",
            "decision revision must increase",
        )
    for item in prior:
        item["status"] = "superseded"
        item["superseded_at"] = now
    record = {
        **candidate,
        "status": "pending",
        "opened_at": now,
        "resolved_at": None,
        "selected_option": None,
        "resolution_source": None,
        "resolution_receipt_id": None,
    }
    value["pending_decisions"].append(record)
    return record, True


def resolve_decision(
    value: dict[str, object],
    *,
    decision_class: str,
    decision_key: str,
    revision: int,
    payload_digest: str,
    input_version: str,
    selected_option: str,
    resolution_source: str,
    resolution_receipt_id: Optional[str],
    now: float,
) -> dict[str, object]:
    matches = [
        item
        for item in value.get("pending_decisions", [])
        if isinstance(item, dict)
        and item.get("decision_key") == decision_key
        and item.get("revision") == revision
    ]
    if len(matches) != 1:
        raise BoundedExecutionError(
            "DECISION_NOT_FOUND",
            "decision resolution requires one exact decision identity",
        )
    decision = matches[0]
    expected = {
        "decision_class": decision_class,
        "payload_digest": payload_digest,
        "input_version": input_version,
    }
    if any(decision.get(key) != item for key, item in expected.items()):
        raise BoundedExecutionError(
            "DECISION_IDENTITY_MISMATCH",
            "decision resolution identity does not match the pending decision",
        )
    if decision.get("status") != "pending":
        raise BoundedExecutionError(
            "DECISION_NOT_PENDING",
            "decision is not pending",
        )
    if selected_option not in decision.get("options", []):
        raise BoundedExecutionError(
            "DECISION_OPTION_INVALID",
            "selected option is not part of the immutable decision",
        )
    if decision_class == "delivery-human-gated":
        if resolution_source != "user-explicit" or resolution_receipt_id is not None:
            raise BoundedExecutionError(
                "EXPLICIT_USER_DECISION_REQUIRED",
                "human-gated decisions require one explicit user-bound choice",
            )
    elif decision_class == "product-impacting":
        if resolution_source != "product-handoff" or not resolution_receipt_id:
            raise BoundedExecutionError(
                "PRODUCT_HANDOFF_REQUIRED",
                "product-impacting decisions require an exact Product handoff receipt",
            )
    decision["status"] = "resolved"
    decision["resolved_at"] = now
    decision["selected_option"] = selected_option
    decision["resolution_source"] = resolution_source
    decision["resolution_receipt_id"] = resolution_receipt_id
    return decision


def revoke_execution_lease(
    value: dict[str, object],
    *,
    reason: str,
) -> None:
    _required_text(reason, "revocation reason")
    wrapper, _ = _runtime(value)
    if wrapper.get("runtime_status") != "active":
        raise BoundedExecutionError(
            "EXECUTION_LEASE_INACTIVE",
            "only an active execution lease can be revoked",
        )
    wrapper["runtime_status"] = "revoked"
    wrapper["revoked_reason"] = reason
    topology = value.get("topology")
    if isinstance(topology, dict):
        topology["dispatch_frozen"] = True
