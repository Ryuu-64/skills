from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class DeliveryReadinessAssessment:
    """Platform merge blockers plus the fixture's exact-SHA validation blockers."""

    platform_blockers: tuple[str, ...]
    delivery_validation_blockers: tuple[str, ...]
    derived_platform_state: dict[str, Any]

    @property
    def is_ready(self) -> bool:
        return not self.platform_blockers and not self.delivery_validation_blockers


def exact_sha_pair_was_validated(
    validation: object, *, target_sha: str, candidate_sha: str
) -> bool:
    return (
        isinstance(validation, dict)
        and validation.get("target_sha") == target_sha
        and validation.get("candidate_sha") == candidate_sha
        and isinstance(validation.get("result_tree_sha"), str)
        and bool(validation["result_tree_sha"])
    )


def require_mapping(value: object, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be an object")
    return value


def require_list(value: object, field: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    return value


def require_non_empty_string(value: object, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field} must be a non-empty string")
    return value


def require_boolean(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be a boolean")
    return value


def require_non_negative_integer(value: object, field: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def require_timestamp(value: object, field: str) -> datetime:
    text = require_non_empty_string(value, field)
    try:
        timestamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{field} must be an ISO 8601 timestamp") from error
    if timestamp.tzinfo is None:
        raise ValueError(f"{field} must include a time zone")
    return timestamp


def reject_stored_ready_flag(record: dict[str, Any], field: str) -> None:
    if "ready" in record:
        raise ValueError(f"{field}.ready is derived and must not be stored")
