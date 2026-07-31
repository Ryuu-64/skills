#!/usr/bin/env python3
"""Durable local state for accepted delivery handoffs and delivery goals."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from typing import Any, Optional, Sequence

from bounded_execution import (
    BoundedExecutionError,
    CYCLE_TERMINAL_STATES,
    PROGRESS_DELTA_KEYS,
    assert_dispatch_budget,
    close_cycle,
    contract_digest,
    migrate_legacy_snapshot,
    open_decision,
    record_dispatch_reservation,
    record_usage,
    resolve_decision,
    revoke_execution_lease,
    usage_input,
    validate_bounded_snapshot,
    validate_execution_lease,
    validate_requirement_ref,
    validate_scope_contract,
)
from orchestration_core import (
    TransitionError,
    accept_handback,
    accept_work,
    acknowledge_dispatch,
    begin_dispatch,
    complete_goal,
    initial_snapshot,
    validate_work_identity,
)


DATABASE_SCHEMA_VERSION = 4
DATABASE_SCHEMA_UPGRADE_FROM = {1, 2, 3}
SNAPSHOT_SCHEMA_VERSION = 3
MAX_JSON_BYTES = 2 * 1024 * 1024
SNAPSHOT_KEYS = {
    "schema_version",
    "goal_status",
    "goal_contract",
    "topology",
    "work_items",
    "attempts",
    "claims",
    "external_effects",
    "reviews",
    "budget",
    "artifacts",
    "blockers",
    "pending_reconciliation",
    "coordinator_writer_policy",
    "scope_deviations",
    "completion_gaps",
    "continuation_scan",
    "scope_contract",
    "accepted_requirement_ref",
    "execution_lease",
    "cycles",
    "usage_records",
    "pending_decisions",
    "cancellation_intents",
}
SNAPSHOT_V2_KEYS = SNAPSHOT_KEYS - {
    "scope_contract",
    "accepted_requirement_ref",
    "execution_lease",
    "cycles",
    "usage_records",
    "pending_decisions",
    "cancellation_intents",
}
SNAPSHOT_V1_KEYS = SNAPSHOT_V2_KEYS - {
    "completion_gaps",
    "continuation_scan",
}
SNAPSHOT_REQUIRED_TYPES = {
    "goal_status": str,
    "goal_contract": dict,
    "topology": dict,
    "work_items": list,
    "attempts": list,
    "claims": list,
    "external_effects": list,
    "reviews": list,
    "budget": dict,
    "artifacts": list,
    "blockers": list,
    "pending_reconciliation": list,
    "coordinator_writer_policy": str,
    "scope_deviations": list,
    "completion_gaps": list,
    "cycles": list,
    "usage_records": list,
    "pending_decisions": list,
    "cancellation_intents": list,
}
COORDINATOR_WRITER_POLICIES = {
    "forbidden",
    "explicit-transfer-only",
    "direct-eligible",
}
GOAL_STATUSES = {
    "planned",
    "running",
    "blocked",
    "needs_user",
    "unavailable",
    "complete",
}
FORBIDDEN_FIELD_NAMES = {
    "api_key",
    "access_token",
    "refresh_token",
    "password",
    "private_key",
    "raw_prompt",
    "prompt",
    "transcript",
    "messages",
    "secret",
    "secrets",
}
DISPATCH_INTENT_STATUSES = {
    "intent",
    "pending_creation",
    "pending_dispatch",
}
COMPLETION_GAP_CLASSIFICATIONS = {
    "executable",
    "scoutable",
    "running",
    "blocked",
    "needs_user",
    "out_of_scope",
}
COMPLETION_GAP_KEYS = {
    "gap_id",
    "statement",
    "evidence_refs",
    "classification",
    "covered_by_work_item",
    "blocker",
    "recheck_trigger",
}
CONTINUATION_SCAN_KEYS = {
    "scan_id",
    "last_material_event",
    "input_version",
    "derived_work_items",
    "unresolved_count",
    "stale",
}


class StateError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def canonical_json(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def validate_identifier(name: str, value: str) -> None:
    if not value or len(value) > 240 or "\x00" in value:
        raise StateError("INVALID_ARGUMENT", f"{name} must be 1-240 characters")


def reject_sensitive_fields(value: object, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise StateError(
                    "INVALID_SNAPSHOT",
                    f"{path} contains a non-string field name",
                )
            if key.lower() in FORBIDDEN_FIELD_NAMES:
                raise StateError(
                    "INVALID_SNAPSHOT",
                    f"{path}.{key} is forbidden in coordinator state",
                )
            reject_sensitive_fields(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            reject_sensitive_fields(item, f"{path}[{index}]")


def migrate_snapshot(value: object) -> object:
    if not isinstance(value, dict):
        return value
    version = value.get("schema_version")
    if version == SNAPSHOT_SCHEMA_VERSION:
        return value
    migrated = dict(value)
    if version == 1 and set(value) == SNAPSHOT_V1_KEYS:
        migrated["schema_version"] = 2
        migrated["completion_gaps"] = []
        migrated["continuation_scan"] = None
        version = 2
    if version == 2 and set(migrated) == SNAPSHOT_V2_KEYS:
        return migrate_legacy_snapshot(migrated)
    return value


def validate_completion_gap(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != COMPLETION_GAP_KEYS:
        raise StateError(
            "INVALID_COMPLETION_GAP",
            "completion gap must use the exact seven-field schema",
        )
    gap_id = value.get("gap_id")
    statement = value.get("statement")
    evidence_refs = value.get("evidence_refs")
    classification = value.get("classification")
    covered = value.get("covered_by_work_item")
    blocker = value.get("blocker")
    recheck_trigger = value.get("recheck_trigger")
    if not isinstance(gap_id, str) or not gap_id:
        raise StateError("INVALID_COMPLETION_GAP", "gap_id is required")
    if not isinstance(statement, str) or not statement:
        raise StateError("INVALID_COMPLETION_GAP", "statement is required")
    if (
        not isinstance(evidence_refs, list)
        or not evidence_refs
        or any(not isinstance(item, str) or not item for item in evidence_refs)
    ):
        raise StateError(
            "INVALID_COMPLETION_GAP",
            "evidence_refs must contain at least one reference",
        )
    if classification not in COMPLETION_GAP_CLASSIFICATIONS:
        raise StateError(
            "INVALID_COMPLETION_GAP",
            "classification is unsupported",
        )
    for name, item in (
        ("covered_by_work_item", covered),
        ("blocker", blocker),
        ("recheck_trigger", recheck_trigger),
    ):
        if item is not None and (not isinstance(item, str) or not item):
            raise StateError(
                "INVALID_COMPLETION_GAP",
                f"{name} must be a non-empty string or null",
            )
    if classification == "running":
        if covered is None or recheck_trigger is None or blocker is not None:
            raise StateError(
                "INVALID_COMPLETION_GAP",
                "running gaps require coverage and recheck_trigger only",
            )
    elif classification in {"blocked", "needs_user"}:
        if covered is not None or blocker is None or recheck_trigger is None:
            raise StateError(
                "INVALID_COMPLETION_GAP",
                f"{classification} gaps require blocker and recheck_trigger",
            )
    elif any(item is not None for item in (covered, blocker, recheck_trigger)):
        raise StateError(
            "INVALID_COMPLETION_GAP",
            f"{classification} gaps cannot carry coverage or blockers",
        )
    return value


def validate_snapshot(value: object) -> dict[str, object]:
    value = migrate_snapshot(value)
    if not isinstance(value, dict):
        raise StateError("INVALID_SNAPSHOT", "snapshot must be a JSON object")
    actual_keys = set(value)
    if actual_keys != SNAPSHOT_KEYS:
        missing = sorted(SNAPSHOT_KEYS - actual_keys)
        extra = sorted(actual_keys - SNAPSHOT_KEYS)
        raise StateError(
            "INVALID_SNAPSHOT",
            f"snapshot keys mismatch; missing={missing}; extra={extra}",
        )
    if value.get("schema_version") != SNAPSHOT_SCHEMA_VERSION:
        raise StateError(
            "INVALID_SNAPSHOT",
            f"snapshot schema_version must be {SNAPSHOT_SCHEMA_VERSION}",
        )
    for key, expected_type in SNAPSHOT_REQUIRED_TYPES.items():
        if not isinstance(value[key], expected_type):
            raise StateError(
                "INVALID_SNAPSHOT",
                f"snapshot.{key} must be {expected_type.__name__}",
            )
    if value["goal_status"] not in GOAL_STATUSES:
        raise StateError(
            "INVALID_SNAPSHOT",
            f"snapshot.goal_status must be one of {sorted(GOAL_STATUSES)}",
        )
    if value["coordinator_writer_policy"] not in COORDINATOR_WRITER_POLICIES:
        raise StateError(
            "INVALID_SNAPSHOT",
            "snapshot.coordinator_writer_policy must be one of "
            f"{sorted(COORDINATOR_WRITER_POLICIES)}",
        )
    continuation_scan = value["continuation_scan"]
    if continuation_scan is not None and not isinstance(continuation_scan, dict):
        raise StateError(
            "INVALID_SNAPSHOT",
            "snapshot.continuation_scan must be an object or null",
        )
    if isinstance(continuation_scan, dict):
        if set(continuation_scan) != CONTINUATION_SCAN_KEYS:
            raise StateError(
                "INVALID_SNAPSHOT",
                "snapshot.continuation_scan keys mismatch",
            )
        if any(
            not isinstance(continuation_scan.get(key), str)
            or not continuation_scan.get(key)
            for key in ("scan_id", "last_material_event", "input_version")
        ):
            raise StateError(
                "INVALID_SNAPSHOT",
                "continuation scan identity fields are required",
            )
        if not isinstance(continuation_scan.get("derived_work_items"), list):
            raise StateError(
                "INVALID_SNAPSHOT",
                "continuation scan derived_work_items must be a list",
            )
        if not isinstance(continuation_scan.get("unresolved_count"), int):
            raise StateError(
                "INVALID_SNAPSHOT",
                "continuation scan unresolved_count must be an integer",
            )
        if not isinstance(continuation_scan.get("stale"), bool):
            raise StateError(
                "INVALID_SNAPSHOT",
                "continuation scan stale must be boolean",
            )
    seen_gap_ids: set[str] = set()
    for gap in value["completion_gaps"]:
        validated_gap = validate_completion_gap(gap)
        gap_id = str(validated_gap["gap_id"])
        if gap_id in seen_gap_ids:
            raise StateError(
                "INVALID_COMPLETION_GAP",
                f"duplicate gap_id={gap_id}",
            )
        seen_gap_ids.add(gap_id)
    if isinstance(continuation_scan, dict):
        expected_derived = [
            gap["covered_by_work_item"]
            for gap in value["completion_gaps"]
            if gap["covered_by_work_item"] is not None
        ]
        expected_unresolved = sum(
            gap["classification"] != "out_of_scope"
            for gap in value["completion_gaps"]
        )
        if continuation_scan["derived_work_items"] != expected_derived:
            raise StateError(
                "INVALID_SNAPSHOT",
                "continuation scan derived_work_items mismatch",
            )
        if continuation_scan["unresolved_count"] != expected_unresolved:
            raise StateError(
                "INVALID_SNAPSHOT",
                "continuation scan unresolved_count mismatch",
            )
    elif value["completion_gaps"]:
        raise StateError(
            "INVALID_SNAPSHOT",
            "completion gaps require a continuation scan",
        )
    try:
        validate_bounded_snapshot(value)
    except BoundedExecutionError as error:
        raise StateError(error.code, error.message) from error
    reject_sensitive_fields(value)
    return value


def validate_local_state_topology(
    value: dict[str, object],
    *,
    dispatch_frozen: bool,
) -> dict[str, object]:
    topology = value["topology"]
    if topology.get("state_backend") != "local-sqlite":
        raise StateError(
            "INVALID_INITIAL_STATE",
            "snapshot.topology.state_backend must be local-sqlite",
        )
    if topology.get("dispatch_frozen") is not dispatch_frozen:
        raise StateError(
            "INVALID_INITIAL_STATE",
            "snapshot.topology.dispatch_frozen has the wrong initial value",
        )
    return topology


def validate_fresh_initial_state(value: dict[str, object]) -> None:
    topology = validate_local_state_topology(value, dispatch_frozen=False)
    bootstrap = topology.get("bootstrap")
    if isinstance(bootstrap, dict) and bootstrap.get("mode") == "reconstructed":
        raise StateError(
            "INVALID_INITIAL_STATE",
            "use bootstrap-goal for reconstructed coordinator state",
        )


def validate_bootstrap_state(value: dict[str, object]) -> dict[str, object]:
    try:
        topology = validate_local_state_topology(value, dispatch_frozen=True)
    except StateError as error:
        raise StateError("INVALID_BOOTSTRAP", error.message) from error
    bootstrap = topology.get("bootstrap")
    if (
        not isinstance(bootstrap, dict)
        or bootstrap.get("mode") != "reconstructed"
        or bootstrap.get("history_complete") is not False
    ):
        raise StateError(
            "INVALID_BOOTSTRAP",
            "bootstrap must declare reconstructed mode and incomplete history",
        )
    if not value["pending_reconciliation"]:
        raise StateError(
            "INVALID_BOOTSTRAP",
            "reconstructed state must start frozen with pending reconciliation",
        )
    return bootstrap


def read_json(path_value: str, *, snapshot: bool = False) -> object:
    if path_value == "-":
        raw = sys.stdin.buffer.read(MAX_JSON_BYTES + 1)
    else:
        path = Path(path_value)
        try:
            size = path.stat().st_size
        except OSError as error:
            raise StateError("INPUT_ERROR", str(error)) from error
        if size > MAX_JSON_BYTES:
            raise StateError("INPUT_ERROR", "JSON input exceeds 2 MiB")
        try:
            raw = path.read_bytes()
        except OSError as error:
            raise StateError("INPUT_ERROR", str(error)) from error
    if len(raw) > MAX_JSON_BYTES:
        raise StateError("INPUT_ERROR", "JSON input exceeds 2 MiB")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise StateError("INPUT_ERROR", f"invalid UTF-8 JSON: {error}") from error
    if snapshot:
        return validate_snapshot(value)
    reject_sensitive_fields(value)
    return value


def state_root_from_args(value: str) -> Path:
    return Path(value).expanduser().resolve()


def harden_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise StateError("UNSAFE_STATE_ROOT", f"not a real directory: {path}")
    if os.name == "posix":
        path.chmod(0o700)


def harden_file(path: Path) -> None:
    if os.name == "posix":
        path.chmod(0o600)


class StateStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        harden_directory(root)
        self.database_path = root / "state.sqlite3"
        self.connection = sqlite3.connect(
            str(self.database_path),
            timeout=10,
            isolation_level=None,
        )
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self._check_existing_schema()
        self.connection.execute("PRAGMA journal_mode = DELETE")
        self.connection.execute("PRAGMA synchronous = FULL")
        self.connection.execute("PRAGMA busy_timeout = 10000")
        self._initialize_schema()
        self._migrate_legacy_snapshots()
        harden_file(self.database_path)

    def close(self) -> None:
        self.connection.close()

    def _check_existing_schema(self) -> None:
        tables = {
            row["name"]
            for row in self.connection.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                """
            ).fetchall()
        }
        if not tables:
            return
        if "metadata" not in tables:
            raise StateError(
                "DATABASE_SCHEMA_UNSUPPORTED",
                "existing database has no schema metadata",
            )
        row = self.connection.execute(
            "SELECT value FROM metadata WHERE key = 'schema_version'"
        ).fetchone()
        version = row["value"] if row is not None else "missing"
        supported = {
            str(DATABASE_SCHEMA_VERSION),
            *(str(item) for item in DATABASE_SCHEMA_UPGRADE_FROM),
        }
        if version not in supported:
            raise StateError(
                "DATABASE_SCHEMA_UNSUPPORTED",
                f"database schema {version} is not supported",
            )

    def _initialize_schema(self) -> None:
        self.connection.executescript(
            f"""
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS goals (
                scope_key TEXT NOT NULL,
                goal_id TEXT NOT NULL,
                state_version INTEGER NOT NULL,
                snapshot_json TEXT NOT NULL,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                PRIMARY KEY (scope_key, goal_id)
            );
            CREATE TABLE IF NOT EXISTS events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope_key TEXT NOT NULL,
                goal_id TEXT NOT NULL,
                state_version INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                coordinator_id TEXT NOT NULL,
                lease_epoch INTEGER NOT NULL,
                recorded_at REAL NOT NULL,
                FOREIGN KEY (scope_key, goal_id)
                    REFERENCES goals(scope_key, goal_id)
            );
            CREATE TABLE IF NOT EXISTS leases (
                scope_key TEXT NOT NULL,
                goal_id TEXT NOT NULL,
                coordinator_id TEXT NOT NULL,
                lease_epoch INTEGER NOT NULL,
                expires_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                PRIMARY KEY (scope_key, goal_id),
                FOREIGN KEY (scope_key, goal_id)
                    REFERENCES goals(scope_key, goal_id)
            );
            CREATE TABLE IF NOT EXISTS dispatch_permits (
                permit_id TEXT PRIMARY KEY,
                scope_key TEXT NOT NULL,
                goal_id TEXT NOT NULL,
                state_version INTEGER NOT NULL,
                coordinator_id TEXT NOT NULL,
                lease_epoch INTEGER NOT NULL,
                effect_id TEXT NOT NULL,
                issued_at REAL NOT NULL,
                UNIQUE(
                    scope_key, goal_id, state_version, lease_epoch, effect_id
                ),
                FOREIGN KEY (scope_key, goal_id)
                    REFERENCES goals(scope_key, goal_id)
            );
            CREATE TABLE IF NOT EXISTS delivery_handoffs (
                scope_key TEXT NOT NULL,
                handoff_id TEXT NOT NULL,
                state_version INTEGER NOT NULL,
                requirement_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                payload_digest TEXT NOT NULL,
                goal_id TEXT NOT NULL,
                receiver_id TEXT NOT NULL,
                receipt_id TEXT NOT NULL,
                received_at TEXT NOT NULL,
                feedback_id TEXT,
                feedback_revision INTEGER,
                feedback_payload_digest TEXT,
                selected_option TEXT,
                scope_contract_digest TEXT,
                PRIMARY KEY (scope_key, handoff_id),
                UNIQUE (scope_key, goal_id)
            );
            COMMIT;
            """
        )
        self.begin()
        try:
            handoff_columns = {
                row["name"]
                for row in self.connection.execute(
                    "PRAGMA table_info(delivery_handoffs)"
                ).fetchall()
            }
            for name, declaration in (
                ("feedback_id", "TEXT"),
                ("feedback_revision", "INTEGER"),
                ("feedback_payload_digest", "TEXT"),
                ("selected_option", "TEXT"),
                ("scope_contract_digest", "TEXT"),
            ):
                if name not in handoff_columns:
                    self.connection.execute(
                        f"ALTER TABLE delivery_handoffs "
                        f"ADD COLUMN {name} {declaration}"
                    )
            self.connection.execute(
                """
                INSERT INTO metadata(key, value)
                VALUES('schema_version', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                WHERE metadata.value IN (?, '3', '2', '1')
                """,
                (
                    str(DATABASE_SCHEMA_VERSION),
                    str(DATABASE_SCHEMA_VERSION),
                ),
            )
            self.commit()
        except Exception:
            self.rollback()
            raise
        row = self.connection.execute(
            "SELECT value FROM metadata WHERE key = 'schema_version'"
        ).fetchone()
        if row is None or row["value"] != str(DATABASE_SCHEMA_VERSION):
            raise StateError(
                "DATABASE_SCHEMA_UNSUPPORTED",
                "database schema migration did not reach the current version",
            )

    def _migrate_legacy_snapshots(self) -> None:
        """Upgrade stored snapshots to the current fail-closed schema."""
        self.begin()
        try:
            rows = self.connection.execute(
                """
                SELECT scope_key, goal_id, snapshot_json
                FROM goals
                ORDER BY scope_key, goal_id
                """
            ).fetchall()
            updates: list[tuple[str, str, str]] = []
            for row in rows:
                try:
                    value = json.loads(row["snapshot_json"])
                except json.JSONDecodeError as error:
                    raise StateError(
                        "DATABASE_SCHEMA_UNSUPPORTED",
                        f"stored snapshot is invalid JSON: {error}",
                    ) from error
                if not isinstance(value, dict):
                    raise StateError(
                        "DATABASE_SCHEMA_UNSUPPORTED",
                        "stored snapshot is not a JSON object",
                    )
                changed = False
                if "coordinator_writer_policy" not in value:
                    value["coordinator_writer_policy"] = "forbidden"
                    changed = True
                if "scope_deviations" not in value:
                    value["scope_deviations"] = []
                    changed = True
                try:
                    migrated = validate_snapshot(value)
                except StateError as error:
                    raise StateError(
                        "DATABASE_SCHEMA_UNSUPPORTED",
                        f"stored snapshot cannot be migrated: {error.message}",
                    ) from error
                if migrated != value:
                    value = migrated
                    changed = True
                if changed:
                    updates.append(
                        (
                            canonical_json(value),
                            row["scope_key"],
                            row["goal_id"],
                        )
                    )
            self.connection.executemany(
                """
                UPDATE goals SET snapshot_json = ?
                WHERE scope_key = ? AND goal_id = ?
                """,
                updates,
            )
            self.commit()
        except Exception:
            self.rollback()
            raise

    def begin(self) -> None:
        self.connection.execute("BEGIN IMMEDIATE")

    def commit(self) -> None:
        self.connection.execute("COMMIT")

    def rollback(self) -> None:
        if self.connection.in_transaction:
            self.connection.execute("ROLLBACK")

    def require_goal(self, scope_key: str, goal_id: str) -> sqlite3.Row:
        row = self.connection.execute(
            """
            SELECT scope_key, goal_id, state_version, snapshot_json,
                   created_at, updated_at
            FROM goals WHERE scope_key = ? AND goal_id = ?
            """,
            (scope_key, goal_id),
        ).fetchone()
        if row is None:
            raise StateError("GOAL_NOT_FOUND", "goal checkpoint does not exist")
        return row

    def require_lease(
        self,
        scope_key: str,
        goal_id: str,
        coordinator_id: str,
        lease_epoch: int,
        now: float,
    ) -> sqlite3.Row:
        row = self.connection.execute(
            """
            SELECT coordinator_id, lease_epoch, expires_at
            FROM leases WHERE scope_key = ? AND goal_id = ?
            """,
            (scope_key, goal_id),
        ).fetchone()
        if (
            row is None
            or row["coordinator_id"] != coordinator_id
            or row["lease_epoch"] != lease_epoch
            or row["expires_at"] <= now
        ):
            raise StateError(
                "FENCED",
                "coordinator does not hold the current unexpired lease epoch",
                4,
            )
        return row

    def require_active_coordinator(
        self,
        scope_key: str,
        goal_id: str,
        coordinator_id: str,
        now: float,
    ) -> sqlite3.Row:
        row = self.connection.execute(
            """
            SELECT coordinator_id, lease_epoch, expires_at
            FROM leases WHERE scope_key = ? AND goal_id = ?
            """,
            (scope_key, goal_id),
        ).fetchone()
        if (
            row is None
            or row["coordinator_id"] != coordinator_id
            or row["expires_at"] <= now
        ):
            raise StateError(
                "FENCED",
                "coordinator does not hold the current unexpired lease",
                4,
            )
        return row


def create_goal(
    store: StateStore,
    args: argparse.Namespace,
    *,
    event_type: str,
    value: dict[str, object],
) -> dict[str, object]:
    validate_identifier("scope_key", args.scope_key)
    validate_identifier("goal_id", args.goal_id)
    validate_identifier("coordinator_id", args.coordinator_id)
    goal_contract = value.get("goal_contract")
    if (
        not isinstance(goal_contract, dict)
        or goal_contract.get("goal_id") != args.goal_id
    ):
        raise StateError(
            "GOAL_IDENTITY_MISMATCH",
            "snapshot goal_contract.goal_id must match --goal-id",
            6,
        )
    now = time.time()
    store.begin()
    try:
        handoff = store.connection.execute(
            """
            SELECT handoff_id, requirement_id, revision, payload_digest,
                   scope_contract_digest
            FROM delivery_handoffs
            WHERE scope_key = ? AND goal_id = ?
            """,
            (args.scope_key, args.goal_id),
        ).fetchone()
        requested_handoff = getattr(args, "handoff_id", None)
        if handoff is not None and requested_handoff != handoff["handoff_id"]:
            raise StateError(
                "HANDOFF_REQUIRED",
                "goal ID is reserved by an accepted product handoff",
                6,
            )
        if requested_handoff is not None and handoff is None:
            raise StateError(
                "HANDOFF_NOT_FOUND",
                "exact handoff binding was not accepted",
                6,
            )
        if requested_handoff is not None and handoff is not None:
            requirement_ref = value.get("accepted_requirement_ref")
            expected_requirement = (
                requirement_ref.get("requirement_id"),
                requirement_ref.get("revision"),
                requirement_ref.get("payload_digest"),
            ) if isinstance(requirement_ref, dict) else (None, None, None)
            actual_requirement = (
                handoff["requirement_id"],
                handoff["revision"],
                handoff["payload_digest"],
            )
            scope_value = value.get("scope_contract")
            expected_scope_digest = (
                contract_digest(scope_value)
                if isinstance(scope_value, dict)
                else None
            )
            if (
                expected_requirement != actual_requirement
                or handoff["scope_contract_digest"] != expected_scope_digest
            ):
                raise StateError(
                    "HANDOFF_IDENTITY_MISMATCH",
                    "goal initialization does not match the accepted handoff",
                    6,
                )
        existing = store.connection.execute(
            "SELECT 1 FROM goals WHERE scope_key = ? AND goal_id = ?",
            (args.scope_key, args.goal_id),
        ).fetchone()
        if existing is not None:
            raise StateError("GOAL_EXISTS", "goal checkpoint already exists")
        store.connection.execute(
            """
            INSERT INTO goals(
                scope_key, goal_id, state_version, snapshot_json,
                created_at, updated_at
            ) VALUES(?, ?, 1, ?, ?, ?)
            """,
            (
                args.scope_key,
                args.goal_id,
                canonical_json(value),
                now,
                now,
            ),
        )
        store.connection.execute(
            """
            INSERT INTO leases(
                scope_key, goal_id, coordinator_id, lease_epoch,
                expires_at, updated_at
            ) VALUES(?, ?, ?, 1, ?, ?)
            """,
            (
                args.scope_key,
                args.goal_id,
                args.coordinator_id,
                now + args.lease_seconds,
                now,
            ),
        )
        store.connection.execute(
            """
            INSERT INTO events(
                scope_key, goal_id, state_version, event_type, payload_json,
                coordinator_id, lease_epoch, recorded_at
            ) VALUES(?, ?, 1, ?, '{}', ?, 1, ?)
            """,
            (
                args.scope_key,
                args.goal_id,
                event_type,
                args.coordinator_id,
                now,
            ),
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return {
        "ok": True,
        "scope_key": args.scope_key,
        "goal_id": args.goal_id,
        "state_version": 1,
        "lease_epoch": 1,
        "lease_expires_at": now + args.lease_seconds,
    }


def semantic_receipt(
    *,
    action: str,
    state_version: int,
    identity: dict[str, str],
    next_action: str,
    permit_id: Optional[str] = None,
) -> dict[str, object]:
    receipt: dict[str, object] = {
        "ok": True,
        "action": action,
        "state_version": state_version,
        "identity": identity,
        "next_action": next_action,
    }
    if permit_id is not None:
        receipt["permit_id"] = permit_id
    return receipt


def handoff_identity(args: argparse.Namespace) -> dict[str, object]:
    return {
        "scope_key": args.scope_key,
        "handoff_id": args.handoff_id,
        "requirement_id": args.requirement_id,
        "revision": args.revision,
        "payload_digest": args.payload_digest,
        "goal_id": args.goal_id,
        "feedback_id": args.feedback_id,
        "feedback_revision": args.feedback_revision,
        "feedback_payload_digest": args.feedback_payload_digest,
        "selected_option": args.selected_option,
        "scope_contract_digest": args.scope_contract_digest,
    }


def handoff_receipt(row: sqlite3.Row) -> dict[str, object]:
    receipt = {
        "schema_version": 1,
        "kind": "handoff_receipt",
        "receipt_id": row["receipt_id"],
        "handoff_id": row["handoff_id"],
        "requirement_id": row["requirement_id"],
        "revision": row["revision"],
        "payload_digest": row["payload_digest"],
        "receiver": {
            "capability": "delivery-partner",
            "identity": row["receiver_id"],
        },
        "received_at": row["received_at"],
        "state": "acknowledged",
    }
    if row["feedback_id"] is not None:
        receipt["feedback_ref"] = {
            "feedback_id": row["feedback_id"],
            "feedback_revision": row["feedback_revision"],
            "payload_digest": row["feedback_payload_digest"],
            "selected_option": row["selected_option"],
        }
    if row["scope_contract_digest"] is not None:
        receipt["scope_contract_digest"] = row["scope_contract_digest"]
    return receipt


def semantic_handoff_accept(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    expected = {
        **handoff_identity(args),
        "receiver_id": args.receiver_id,
    }
    received_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    receipt_digest = hashlib.sha256(
        canonical_json(expected).encode("utf-8")
    ).hexdigest()[:24]
    receipt_id = f"receipt-{receipt_digest}"

    store.begin()
    try:
        existing = store.connection.execute(
            """
            SELECT * FROM delivery_handoffs
            WHERE scope_key = ? AND handoff_id = ?
            """,
            (args.scope_key, args.handoff_id),
        ).fetchone()
        if existing is not None:
            actual = {
                "scope_key": existing["scope_key"],
                "handoff_id": existing["handoff_id"],
                "requirement_id": existing["requirement_id"],
                "revision": existing["revision"],
                "payload_digest": existing["payload_digest"],
                "goal_id": existing["goal_id"],
                "receiver_id": existing["receiver_id"],
                "feedback_id": existing["feedback_id"],
                "feedback_revision": existing["feedback_revision"],
                "feedback_payload_digest": existing["feedback_payload_digest"],
                "selected_option": existing["selected_option"],
                "scope_contract_digest": existing["scope_contract_digest"],
            }
            if actual != expected:
                raise StateError(
                    "HANDOFF_IDENTITY_MISMATCH",
                    "handoff ID is already bound to a different identity",
                    6,
                )
            row = existing
        else:
            existing_goal = store.connection.execute(
                """
                SELECT 1 FROM goals
                WHERE scope_key = ? AND goal_id = ?
                """,
                (args.scope_key, args.goal_id),
            ).fetchone()
            if existing_goal is not None:
                raise StateError(
                    "GOAL_ALREADY_INITIALIZED",
                    "goal ID already exists and cannot be bound retroactively",
                    6,
                )
            goal_binding = store.connection.execute(
                """
                SELECT handoff_id FROM delivery_handoffs
                WHERE scope_key = ? AND goal_id = ?
                """,
                (args.scope_key, args.goal_id),
            ).fetchone()
            if goal_binding is not None:
                raise StateError(
                    "GOAL_ALREADY_BOUND",
                    "goal ID is already bound to another handoff",
                    6,
                )
            store.connection.execute(
                """
                INSERT INTO delivery_handoffs(
                    scope_key, handoff_id, state_version, requirement_id,
                    revision, payload_digest, goal_id, receiver_id,
                    receipt_id, received_at, feedback_id, feedback_revision,
                    feedback_payload_digest, selected_option,
                    scope_contract_digest
                ) VALUES(?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    args.scope_key,
                    args.handoff_id,
                    args.requirement_id,
                    args.revision,
                    args.payload_digest,
                    args.goal_id,
                    args.receiver_id,
                    receipt_id,
                    received_at,
                    args.feedback_id,
                    args.feedback_revision,
                    args.feedback_payload_digest,
                    args.selected_option,
                    args.scope_contract_digest,
                ),
            )
            row = store.connection.execute(
                """
                SELECT * FROM delivery_handoffs
                WHERE scope_key = ? AND handoff_id = ?
                """,
                (args.scope_key, args.handoff_id),
            ).fetchone()
        store.commit()
    except Exception:
        store.rollback()
        raise

    result = semantic_receipt(
        action="handoff-accept",
        state_version=int(row["state_version"]),
        identity={
            "scope_key": row["scope_key"],
            "handoff_id": row["handoff_id"],
            "requirement_id": row["requirement_id"],
            "revision": row["revision"],
            "payload_digest": row["payload_digest"],
            "goal_id": row["goal_id"],
        },
        next_action="goal-init",
    )
    result["receipt"] = handoff_receipt(row)
    return result


def raise_transition(error: TransitionError) -> None:
    raise StateError(error.code, error.message, 6) from error


def write_snapshot_event(
    store: StateStore,
    *,
    args: argparse.Namespace,
    value: dict[str, object],
    identity: dict[str, str],
    event_type: str,
    state_version: int,
    lease_epoch: int,
    now: float,
) -> None:
    validate_snapshot(value)
    store.connection.execute(
        """
        UPDATE goals SET state_version = ?, snapshot_json = ?, updated_at = ?
        WHERE scope_key = ? AND goal_id = ?
        """,
        (
            state_version,
            canonical_json(value),
            now,
            args.scope_key,
            args.goal_id,
        ),
    )
    store.connection.execute(
        """
        INSERT INTO events(
            scope_key, goal_id, state_version, event_type, payload_json,
            coordinator_id, lease_epoch, recorded_at
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            args.scope_key,
            args.goal_id,
            state_version,
            event_type,
            canonical_json(identity),
            args.coordinator_id,
            lease_epoch,
            now,
        ),
    )


def goal_init(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    raw_scope = read_json(args.scope_contract)
    raw_lease = read_json(args.execution_lease)
    try:
        requirement_ref = validate_requirement_ref(
            {
                "requirement_id": args.requirement_id,
                "revision": args.requirement_revision,
                "payload_digest": args.requirement_payload_digest,
            }
        )
        scope_contract = validate_scope_contract(raw_scope)
        execution_lease = validate_execution_lease(
            raw_lease,
            goal_id=args.goal_id,
            scope_contract=scope_contract,
            requirement_ref=requirement_ref,
        )
    except BoundedExecutionError as error:
        raise StateError(error.code, error.message, 6) from error
    lease_budget = execution_lease["budget"]
    for name, requested, expected in (
        (
            "max-total-workers",
            args.max_total_workers,
            lease_budget["max_total_workers"],
        ),
        (
            "max-active-workers",
            args.max_active_workers,
            lease_budget["max_active_workers"],
        ),
    ):
        if requested is not None and requested != expected:
            raise StateError(
                "EXECUTION_LEASE_IDENTITY_MISMATCH",
                f"{name} does not match the execution lease",
                6,
            )
    now = time.time()
    value = initial_snapshot(
        goal_id=args.goal_id,
        objective=args.objective,
        scope=args.scope,
        non_goals=args.non_goal,
        completion_evidence=args.completion_evidence,
        stop_conditions=args.stop_condition,
        writer_policy=args.writer_policy,
        review_policy=args.review_policy,
        topology_kind=args.topology,
        max_total_workers=int(lease_budget["max_total_workers"]),
        max_active_workers=int(lease_budget["max_active_workers"]),
        retry_budget=max(
            0,
            int(lease_budget["max_attempts_per_work_item"]) - 1,
        ),
        queue_scope_key=args.queue_scope_key,
        queue_item_id=args.queue_item_id,
        queue_input_version=args.queue_input_version,
        scope_contract=scope_contract,
        requirement_ref=requirement_ref,
        execution_lease=execution_lease,
        now=now,
    )
    validate_fresh_initial_state(validate_snapshot(value))
    created = create_goal(
        store,
        args,
        event_type="goal_initialized",
        value=value,
    )
    return semantic_receipt(
        action="goal-init",
        state_version=int(created["state_version"]),
        identity={
            "scope_key": args.scope_key,
            "goal_id": args.goal_id,
        },
        next_action="dispatch-begin",
    )


def semantic_dispatch_begin(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        try:
            try:
                if any(
                    isinstance(effect, dict)
                    and effect.get("effect_id") == args.effect_id
                    for effect in current["external_effects"]
                ):
                    raise StateError(
                        "EFFECT_EXISTS",
                        "effect_id is already recorded",
                        6,
                    )
                assert_dispatch_budget(
                    current,
                    now=now,
                    cycle_id=args.cycle_id,
                    work_item_id=args.work_item_id,
                    worker_id=args.worker_id,
                    role=args.role,
                    effect_class=args.effect_class,
                    request_reservation=args.request_reservation,
                    token_reservation=args.token_reservation,
                )
            except BoundedExecutionError as error:
                if error.code in {
                    "EXECUTION_LEASE_EXPIRED",
                    "EXECUTION_BUDGET_EXHAUSTED",
                } and current["execution_lease"]["runtime_status"] in {
                    "expired",
                    "exhausted",
                }:
                    status_version = int(goal["state_version"]) + 1
                    status_identity = {
                        "goal_id": args.goal_id,
                        "lease_id": current["execution_lease"]["contract"][
                            "lease_id"
                        ],
                        "runtime_status": current["execution_lease"][
                            "runtime_status"
                        ],
                    }
                    write_snapshot_event(
                        store,
                        args=args,
                        value=current,
                        identity=status_identity,
                        event_type="execution-lease-status-changed",
                        state_version=status_version,
                        lease_epoch=int(lease["lease_epoch"]),
                        now=now,
                    )
                    store.commit()
                raise
            value, identity = begin_dispatch(
                current,
                coordinator_id=args.coordinator_id,
                goal_id=args.goal_id,
                work_item_id=args.work_item_id,
                attempt_id=args.attempt_id,
                worker_id=args.worker_id,
                task_handle=args.task_handle,
                surface=args.surface,
                input_version=args.input_version,
                effect_id=args.effect_id,
                role=args.role,
                claims=args.claim,
                gap_id=args.gap_id,
                deliverables=args.deliverable,
                verification=args.verification,
            )
            record_dispatch_reservation(
                value,
                now=now,
                cycle_id=args.cycle_id,
                attempt_id=args.attempt_id,
                effect_id=args.effect_id,
                effect_class=args.effect_class,
                request_reservation=args.request_reservation,
                token_reservation=args.token_reservation,
                requested_model=args.requested_model,
                requested_reasoning_effort=args.requested_reasoning_effort,
            )
        except BoundedExecutionError as error:
            raise StateError(error.code, error.message, 6) from error
        except TransitionError as error:
            raise_transition(error)
        next_version = int(goal["state_version"]) + 1
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="dispatch-intent",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        permit_material = canonical_json(
            {
                "scope_key": args.scope_key,
                "goal_id": args.goal_id,
                "state_version": next_version,
                "coordinator_id": args.coordinator_id,
                "lease_epoch": lease["lease_epoch"],
                "effect_id": args.effect_id,
                "snapshot": value,
            }
        )
        permit_id = hashlib.sha256(permit_material.encode("utf-8")).hexdigest()
        store.connection.execute(
            """
            INSERT INTO dispatch_permits(
                permit_id, scope_key, goal_id, state_version, coordinator_id,
                lease_epoch, effect_id, issued_at
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                permit_id,
                args.scope_key,
                args.goal_id,
                next_version,
                args.coordinator_id,
                lease["lease_epoch"],
                args.effect_id,
                now,
            ),
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="dispatch-begin",
        state_version=next_version,
        identity=identity,
        next_action="dispatch-native",
        permit_id=permit_id,
    )


def semantic_dispatch_ack(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        permits = store.connection.execute(
            """
            SELECT permit_id FROM dispatch_permits
            WHERE scope_key = ? AND goal_id = ? AND effect_id = ?
            """,
            (args.scope_key, args.goal_id, args.effect_id),
        ).fetchall()
        if len(permits) != 1:
            raise StateError(
                "DISPATCH_PERMIT_NOT_FOUND",
                "dispatch acknowledgement requires exactly one permit",
                6,
            )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        try:
            value, identity = acknowledge_dispatch(
                current,
                effect_id=args.effect_id,
                task_handle=args.task_handle,
            )
        except TransitionError as error:
            raise_transition(error)
        next_version = int(goal["state_version"]) + 1
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="dispatch-acknowledged",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="dispatch-ack",
        state_version=next_version,
        identity=identity,
        next_action="continuation-scan",
    )


def semantic_handback_accept(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    usage_records: list[Optional[dict[str, object]]] = []
    try:
        for usage_path in args.usage:
            usage_records.append(usage_input(read_json(usage_path)))
    except BoundedExecutionError as error:
        raise StateError(error.code, error.message, 6) from error
    if not usage_records:
        usage_records.append(None)
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        try:
            value, identity, event_type, next_action = accept_handback(
                current,
                effect_id=args.effect_id,
                outcome=args.outcome,
                candidate_identity=args.candidate_identity,
                artifact_refs=args.artifact_ref,
            )
            usage_ids = [
                record_usage(
                    value,
                    attempt_id=str(identity["attempt_id"]),
                    usage=usage,
                    usage_index=index,
                )
                for index, usage in enumerate(usage_records, start=1)
            ]
            identity["usage_ids"] = usage_ids
        except BoundedExecutionError as error:
            raise StateError(error.code, error.message, 6) from error
        except TransitionError as error:
            raise_transition(error)
        next_version = int(goal["state_version"]) + 1
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type=event_type,
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="handback-accept",
        state_version=next_version,
        identity=identity,
        next_action=next_action,
    )


def continuation_next_action(gaps: list[dict[str, object]]) -> str:
    classifications = {str(gap["classification"]) for gap in gaps}
    if classifications.intersection({"executable", "scoutable"}):
        return "dispatch-begin"
    if "running" in classifications:
        return "wait-ready"
    if "needs_user" in classifications:
        return "report-needs-user"
    if "blocked" in classifications:
        return "wait-ready"
    if "out_of_scope" in classifications:
        return "record-out-of-scope-and-rescan"
    return "goal-complete"


def parse_completion_gaps(raw_gaps: list[str]) -> list[dict[str, object]]:
    gaps: list[dict[str, object]] = []
    for raw in raw_gaps:
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as error:
            raise StateError(
                "INVALID_COMPLETION_GAP",
                f"gap is not valid JSON: {error}",
            ) from error
        gaps.append(validate_completion_gap(value))
    if len({str(gap["gap_id"]) for gap in gaps}) != len(gaps):
        raise StateError(
            "INVALID_COMPLETION_GAP",
            "gap_id values must be unique within one scan",
        )
    reject_sensitive_fields(gaps)
    return gaps


def semantic_continuation_scan(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    gaps = parse_completion_gaps(args.gap)
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        if current["goal_status"] != "running":
            raise StateError("GOAL_NOT_RUNNING", "goal is not running", 6)
        active_work_item_ids = {
            str(item.get("work_item_id"))
            for item in current["work_items"]
            if isinstance(item, dict)
            and item.get("state") == "running"
            and item.get("work_item_id")
        }
        covered_running_ids = {
            str(gap["covered_by_work_item"])
            for gap in gaps
            if gap["classification"] == "running"
        }
        for gap in gaps:
            if gap["classification"] == "running":
                try:
                    validate_work_identity(
                        current,
                        work_item_id=str(gap["covered_by_work_item"]),
                        work_status="running",
                        attempt_status="running",
                        claim_status="active",
                    )
                except TransitionError as error:
                    raise_transition(error)
        if covered_running_ids != active_work_item_ids:
            raise StateError(
                "CONTINUATION_GAP_COVERAGE_MISMATCH",
                "running gaps must exactly cover all active work items",
                6,
            )
        value = dict(current)
        value["completion_gaps"] = gaps
        value["continuation_scan"] = {
            "scan_id": args.scan_id,
            "last_material_event": args.material_event,
            "input_version": args.input_version,
            "derived_work_items": [
                gap["covered_by_work_item"]
                for gap in gaps
                if gap["covered_by_work_item"] is not None
            ],
            "unresolved_count": sum(
                gap["classification"] != "out_of_scope"
                for gap in gaps
            ),
            "stale": False,
        }
        next_version = int(goal["state_version"]) + 1
        identity = {
            "goal_id": args.goal_id,
            "scan_id": args.scan_id,
            "input_version": args.input_version,
        }
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="continuation-scanned",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="continuation-scan",
        state_version=next_version,
        identity=identity,
        next_action=continuation_next_action(gaps),
    )


def semantic_wait_ready(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        scan = current["continuation_scan"]
        if (
            not isinstance(scan, dict)
            or scan.get("stale") is not False
            or scan.get("scan_id") != args.scan_id
        ):
            raise StateError(
                "CONTINUATION_SCAN_REQUIRED",
                "wait requires the exact fresh continuation scan",
                6,
            )
        gaps = current["completion_gaps"]
        uncovered = [
            gap
            for gap in gaps
            if gap["classification"] in {"executable", "scoutable"}
            and gap["covered_by_work_item"] is None
        ]
        if uncovered:
            raise StateError(
                "CONTINUATION_WORK_REMAINS",
                "wait is forbidden while ready completion gaps are uncovered",
                6,
            )
        next_action = continuation_next_action(gaps)
        if next_action == "wait-ready":
            classifications = {gap["classification"] for gap in gaps}
            next_action = (
                "wait-material-event"
                if "running" in classifications
                else "wait-recheck-trigger"
            )
        state_version = int(goal["state_version"])
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="wait-ready",
        state_version=state_version,
        identity={"goal_id": args.goal_id, "scan_id": args.scan_id},
        next_action=next_action,
    )


def semantic_work_accept(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        try:
            value, identity = accept_work(
                current,
                coordinator_id=args.coordinator_id,
                effect_id=args.effect_id,
                verification=args.verification,
                review_decision=args.review_decision,
                reviewer_surface=args.reviewer_surface,
            )
        except TransitionError as error:
            raise_transition(error)
        next_version = int(goal["state_version"]) + 1
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="work-accepted",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="work-accept",
        state_version=next_version,
        identity=identity,
        next_action="continuation-scan",
    )


def progress_delta_from_args(args: argparse.Namespace) -> dict[str, list[str]]:
    return {
        "new_candidate_identities": list(args.new_candidate_identity),
        "new_evidence_ids": list(args.new_evidence_id),
        "new_decision_ids": list(args.new_decision_id),
        "closed_risk_ids": list(args.closed_risk_id),
        "terminal_work_item_ids": list(args.terminal_work_item_id),
        "new_executable_unblock_paths": list(
            args.new_executable_unblock_path
        ),
    }


def semantic_cycle_close(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        value = dict(current)
        try:
            terminal_state, next_action = close_cycle(
                value,
                now=now,
                cycle_id=args.cycle_id,
                requested_state=args.terminal_state,
                progress_delta=progress_delta_from_args(args),
            )
        except BoundedExecutionError as error:
            raise StateError(error.code, error.message, 6) from error
        next_version = int(goal["state_version"]) + 1
        identity = {
            "goal_id": args.goal_id,
            "cycle_id": args.cycle_id,
            "terminal_state": terminal_state,
        }
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="cycle-closed",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="cycle-close",
        state_version=next_version,
        identity=identity,
        next_action=next_action,
    )


def semantic_decision_open(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        value = dict(current)
        try:
            decision, changed = open_decision(
                value,
                decision_class=args.decision_class,
                decision_key=args.decision_key,
                revision=args.decision_revision,
                payload_digest=args.decision_payload_digest,
                input_version=args.input_version,
                affected_work_item_ids=args.affected_work_item,
                authorized_effect=args.authorized_effect,
                options=args.option,
                now=now,
            )
        except BoundedExecutionError as error:
            raise StateError(error.code, error.message, 6) from error
        identity = {
            "goal_id": args.goal_id,
            "decision_class": args.decision_class,
            "decision_key": args.decision_key,
            "revision": args.decision_revision,
            "payload_digest": args.decision_payload_digest,
        }
        if changed:
            next_version = int(goal["state_version"]) + 1
            write_snapshot_event(
                store,
                args=args,
                value=value,
                identity=identity,
                event_type="decision-opened",
                state_version=next_version,
                lease_epoch=int(lease["lease_epoch"]),
                now=now,
            )
        else:
            next_version = int(goal["state_version"])
        store.commit()
    except Exception:
        store.rollback()
        raise
    next_action = (
        "route-product"
        if decision["decision_class"] == "product-impacting"
        else "ask-user"
    )
    return semantic_receipt(
        action="decision-open",
        state_version=next_version,
        identity=identity,
        next_action=next_action,
    )


def semantic_decision_resolve(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        value = dict(current)
        if args.decision_class == "product-impacting":
            receipt = store.connection.execute(
                """
                SELECT feedback_id, feedback_revision,
                       feedback_payload_digest, selected_option
                FROM delivery_handoffs
                WHERE scope_key = ? AND receipt_id = ?
                """,
                (args.scope_key, args.resolution_receipt_id),
            ).fetchone()
            if (
                receipt is None
                or receipt["feedback_id"] != args.decision_key
                or receipt["feedback_revision"] != args.decision_revision
                or receipt["feedback_payload_digest"]
                != args.decision_payload_digest
                or receipt["selected_option"] != args.selected_option
            ):
                raise StateError(
                    "PRODUCT_HANDOFF_REQUIRED",
                    "resolution receipt does not bind the exact Product decision",
                    6,
                )
        try:
            decision = resolve_decision(
                value,
                decision_class=args.decision_class,
                decision_key=args.decision_key,
                revision=args.decision_revision,
                payload_digest=args.decision_payload_digest,
                input_version=args.input_version,
                selected_option=args.selected_option,
                resolution_source=args.resolution_source,
                resolution_receipt_id=args.resolution_receipt_id,
                now=now,
            )
        except BoundedExecutionError as error:
            raise StateError(error.code, error.message, 6) from error
        next_action = "resume-with-current-lease"
        if args.decision_class == "product-impacting":
            execution_lease = value["execution_lease"]
            execution_lease["runtime_status"] = "revoked"
            execution_lease["revoked_reason"] = (
                "product decision requires a new accepted execution identity"
            )
            value["topology"]["dispatch_frozen"] = True
            next_action = "require-new-lease"
        next_version = int(goal["state_version"]) + 1
        identity = {
            "goal_id": args.goal_id,
            "decision_class": args.decision_class,
            "decision_key": args.decision_key,
            "revision": args.decision_revision,
            "payload_digest": args.decision_payload_digest,
            "selected_option": decision["selected_option"],
        }
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="decision-resolved",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="decision-resolve",
        state_version=next_version,
        identity=identity,
        next_action=next_action,
    )


def semantic_execution_lease_revoke(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        value = dict(current)
        try:
            revoke_execution_lease(value, reason=args.reason)
        except BoundedExecutionError as error:
            raise StateError(error.code, error.message, 6) from error
        next_version = int(goal["state_version"]) + 1
        identity = {
            "goal_id": args.goal_id,
            "lease_id": value["execution_lease"]["contract"]["lease_id"],
        }
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="execution-lease-revoked",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="execution-lease-revoke",
        state_version=next_version,
        identity=identity,
        next_action="stop",
    )


def semantic_goal_complete(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_active_coordinator(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            now,
        )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        try:
            value, identity = complete_goal(current)
        except TransitionError as error:
            raise_transition(error)
        next_version = int(goal["state_version"]) + 1
        write_snapshot_event(
            store,
            args=args,
            value=value,
            identity=identity,
            event_type="goal-completed",
            state_version=next_version,
            lease_epoch=int(lease["lease_epoch"]),
            now=now,
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return semantic_receipt(
        action="goal-complete",
        state_version=next_version,
        identity=identity,
        next_action="report-complete",
    )


def init_goal(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    value = read_json(args.snapshot, snapshot=True)
    if value.get("execution_lease") is not None:
        raise StateError(
            "SEMANTIC_GOAL_INIT_REQUIRED",
            "active execution authority must be created by goal-init",
            6,
        )
    bootstrap = validate_bootstrap_state(value)
    result = create_goal(
        store,
        args,
        event_type="state_recovered",
        value=value,
    )
    result["dispatch_frozen"] = True
    result["history_complete"] = bootstrap["history_complete"]
    return result


def bootstrap_goal(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    value = read_json(args.snapshot, snapshot=True)
    bootstrap = validate_bootstrap_state(value)
    result = create_goal(
        store,
        args,
        event_type="state_bootstrapped",
        value=value,
    )
    result["dispatch_frozen"] = True
    result["history_complete"] = bootstrap["history_complete"]
    return result


def acquire_lease(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    validate_identifier("coordinator_id", args.coordinator_id)
    now = time.time()
    store.begin()
    try:
        store.require_goal(args.scope_key, args.goal_id)
        current = store.connection.execute(
            """
            SELECT coordinator_id, lease_epoch, expires_at
            FROM leases WHERE scope_key = ? AND goal_id = ?
            """,
            (args.scope_key, args.goal_id),
        ).fetchone()
        if (
            current is not None
            and current["expires_at"] > now
            and current["coordinator_id"] != args.coordinator_id
        ):
            raise StateError(
                "LEASE_HELD",
                "another coordinator holds an unexpired lease",
                4,
            )
        if (
            current is not None
            and current["expires_at"] > now
            and current["coordinator_id"] == args.coordinator_id
        ):
            epoch = current["lease_epoch"]
        else:
            epoch = (current["lease_epoch"] if current is not None else 0) + 1
        expires_at = now + args.lease_seconds
        store.connection.execute(
            """
            INSERT INTO leases(
                scope_key, goal_id, coordinator_id, lease_epoch,
                expires_at, updated_at
            ) VALUES(?, ?, ?, ?, ?, ?)
            ON CONFLICT(scope_key, goal_id) DO UPDATE SET
                coordinator_id = excluded.coordinator_id,
                lease_epoch = excluded.lease_epoch,
                expires_at = excluded.expires_at,
                updated_at = excluded.updated_at
            """,
            (
                args.scope_key,
                args.goal_id,
                args.coordinator_id,
                epoch,
                expires_at,
                now,
            ),
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return {
        "ok": True,
        "scope_key": args.scope_key,
        "goal_id": args.goal_id,
        "coordinator_id": args.coordinator_id,
        "lease_epoch": epoch,
        "lease_expires_at": expires_at,
    }


def renew_lease(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        store.require_goal(args.scope_key, args.goal_id)
        store.require_lease(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            args.lease_epoch,
            now,
        )
        expires_at = now + args.lease_seconds
        store.connection.execute(
            """
            UPDATE leases SET expires_at = ?, updated_at = ?
            WHERE scope_key = ? AND goal_id = ?
            """,
            (expires_at, now, args.scope_key, args.goal_id),
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return {
        "ok": True,
        "lease_epoch": args.lease_epoch,
        "lease_expires_at": expires_at,
    }


def release_lease(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        store.require_goal(args.scope_key, args.goal_id)
        store.require_lease(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            args.lease_epoch,
            now,
        )
        store.connection.execute(
            """
            UPDATE leases SET expires_at = ?, updated_at = ?
            WHERE scope_key = ? AND goal_id = ?
            """,
            (now, now, args.scope_key, args.goal_id),
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return {"ok": True, "released": True, "lease_epoch": args.lease_epoch}


def checkpoint(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    validate_identifier("event_type", args.event_type)
    value = read_json(args.snapshot, snapshot=True)
    event = read_json(args.event)
    if not isinstance(event, dict):
        raise StateError("INVALID_EVENT", "event payload must be a JSON object")
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        store.require_lease(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            args.lease_epoch,
            now,
        )
        if goal["state_version"] != args.expected_version:
            raise StateError(
                "VERSION_CONFLICT",
                f"expected {args.expected_version}, found {goal['state_version']}",
                3,
            )
        current = validate_snapshot(json.loads(goal["snapshot_json"]))
        protected_runtime_fields = (
            "goal_status",
            "topology",
            "scope_contract",
            "accepted_requirement_ref",
            "execution_lease",
            "work_items",
            "attempts",
            "claims",
            "external_effects",
            "reviews",
            "budget",
            "cycles",
            "usage_records",
            "pending_decisions",
            "cancellation_intents",
            "pending_reconciliation",
        )
        if current.get("execution_lease") is not None and any(
            current.get(key) != value.get(key)
            for key in protected_runtime_fields
        ):
            raise StateError(
                "RAW_CHECKPOINT_FORBIDDEN",
                "active bounded state changes require a semantic command",
                6,
            )
        if (
            current.get("execution_lease") is None
            and value.get("execution_lease") is not None
        ):
            raise StateError(
                "EXECUTION_LEASE_REQUIRED",
                "raw checkpoint cannot synthesize missing execution authority",
                6,
            )
        next_version = goal["state_version"] + 1
        store.connection.execute(
            """
            UPDATE goals SET state_version = ?, snapshot_json = ?, updated_at = ?
            WHERE scope_key = ? AND goal_id = ?
            """,
            (
                next_version,
                canonical_json(value),
                now,
                args.scope_key,
                args.goal_id,
            ),
        )
        store.connection.execute(
            """
            INSERT INTO events(
                scope_key, goal_id, state_version, event_type, payload_json,
                coordinator_id, lease_epoch, recorded_at
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                args.scope_key,
                args.goal_id,
                next_version,
                args.event_type,
                canonical_json(event),
                args.coordinator_id,
                args.lease_epoch,
                now,
            ),
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return {
        "ok": True,
        "scope_key": args.scope_key,
        "goal_id": args.goal_id,
        "state_version": next_version,
        "event_type": args.event_type,
    }


def assert_dispatchable(
    store: StateStore,
    args: argparse.Namespace,
) -> dict[str, object]:
    now = time.time()
    store.begin()
    try:
        goal = store.require_goal(args.scope_key, args.goal_id)
        lease = store.require_lease(
            args.scope_key,
            args.goal_id,
            args.coordinator_id,
            args.lease_epoch,
            now,
        )
        if goal["state_version"] != args.expected_version:
            raise StateError(
                "VERSION_CONFLICT",
                f"expected {args.expected_version}, found {goal['state_version']}",
                3,
            )
        value = validate_snapshot(json.loads(goal["snapshot_json"]))
        if value.get("execution_lease") is not None:
            raise StateError(
                "RAW_DISPATCH_UNSUPPORTED",
                "use semantic dispatch-begin for bounded execution",
                6,
            )
        topology = value["topology"]
        if topology.get("state_backend") != "local-sqlite":
            raise StateError(
                "STATE_BACKEND_MISMATCH",
                "dispatch guard requires local-sqlite authoritative state",
                6,
            )
        if topology.get("dispatch_frozen") is not False:
            raise StateError(
                "DISPATCH_FROZEN",
                "dispatch remains frozen until reconciliation is checkpointed",
                6,
            )
        if value["goal_status"] != "running":
            raise StateError(
                "GOAL_NOT_RUNNING",
                "goal_status must be running before dispatch",
                6,
            )
        if value["pending_reconciliation"]:
            raise StateError(
                "RECONCILIATION_REQUIRED",
                "pending reconciliation must be empty before dispatch",
                6,
            )
        matching_effects = [
            effect
            for effect in value["external_effects"]
            if isinstance(effect, dict)
            and effect.get("effect_id") == args.effect_id
        ]
        if (
            len(matching_effects) != 1
            or matching_effects[0].get("status") not in DISPATCH_INTENT_STATUSES
        ):
            raise StateError(
                "EFFECT_INTENT_NOT_FOUND",
                "exactly one pending external-effect intent must match effect-id",
                6,
            )
        existing = store.connection.execute(
            """
            SELECT permit_id FROM dispatch_permits
            WHERE scope_key = ? AND goal_id = ? AND state_version = ?
              AND lease_epoch = ? AND effect_id = ?
            """,
            (
                args.scope_key,
                args.goal_id,
                args.expected_version,
                args.lease_epoch,
                args.effect_id,
            ),
        ).fetchone()
        if existing is not None:
            raise StateError(
                "PERMIT_ALREADY_ISSUED",
                "this state version and effect already received a dispatch permit",
                6,
            )
        permit_material = canonical_json(
            {
                "scope_key": args.scope_key,
                "goal_id": args.goal_id,
                "state_version": args.expected_version,
                "coordinator_id": args.coordinator_id,
                "lease_epoch": args.lease_epoch,
                "effect_id": args.effect_id,
                "snapshot": value,
            }
        )
        permit_id = hashlib.sha256(permit_material.encode("utf-8")).hexdigest()
        store.connection.execute(
            """
            INSERT INTO dispatch_permits(
                permit_id, scope_key, goal_id, state_version, coordinator_id,
                lease_epoch, effect_id, issued_at
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                permit_id,
                args.scope_key,
                args.goal_id,
                args.expected_version,
                args.coordinator_id,
                args.lease_epoch,
                args.effect_id,
                now,
            ),
        )
        store.commit()
    except Exception:
        store.rollback()
        raise
    return {
        "ok": True,
        "dispatchable": True,
        "scope_key": args.scope_key,
        "goal_id": args.goal_id,
        "state_version": args.expected_version,
        "coordinator_id": args.coordinator_id,
        "lease_epoch": args.lease_epoch,
        "lease_expires_at": lease["expires_at"],
        "effect_id": args.effect_id,
        "permit_id": permit_id,
    }


def show(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    goal = store.require_goal(args.scope_key, args.goal_id)
    lease = store.connection.execute(
        """
        SELECT coordinator_id, lease_epoch, expires_at, updated_at
        FROM leases WHERE scope_key = ? AND goal_id = ?
        """,
        (args.scope_key, args.goal_id),
    ).fetchone()
    events = store.connection.execute(
        """
        SELECT event_id, state_version, event_type, payload_json,
               coordinator_id, lease_epoch, recorded_at
        FROM events
        WHERE scope_key = ? AND goal_id = ?
        ORDER BY event_id
        """,
        (args.scope_key, args.goal_id),
    ).fetchall()
    permits = store.connection.execute(
        """
        SELECT permit_id, state_version, coordinator_id, lease_epoch,
               effect_id, issued_at
        FROM dispatch_permits
        WHERE scope_key = ? AND goal_id = ?
        ORDER BY issued_at, permit_id
        """,
        (args.scope_key, args.goal_id),
    ).fetchall()
    now = time.time()
    return {
        "ok": True,
        "scope_key": goal["scope_key"],
        "goal_id": goal["goal_id"],
        "state_version": goal["state_version"],
        "snapshot": json.loads(goal["snapshot_json"]),
        "created_at": goal["created_at"],
        "updated_at": goal["updated_at"],
        "lease": (
            {
                "coordinator_id": lease["coordinator_id"],
                "lease_epoch": lease["lease_epoch"],
                "expires_at": lease["expires_at"],
                "active": lease["expires_at"] > now,
            }
            if lease is not None
            else None
        ),
        "events": [
            {
                "event_id": row["event_id"],
                "state_version": row["state_version"],
                "event_type": row["event_type"],
                "payload": json.loads(row["payload_json"]),
                "coordinator_id": row["coordinator_id"],
                "lease_epoch": row["lease_epoch"],
                "recorded_at": row["recorded_at"],
            }
            for row in events
        ],
        "dispatch_permits": [
            {
                "permit_id": row["permit_id"],
                "state_version": row["state_version"],
                "coordinator_id": row["coordinator_id"],
                "lease_epoch": row["lease_epoch"],
                "effect_id": row["effect_id"],
                "issued_at": row["issued_at"],
            }
            for row in permits
        ],
    }


def list_goals(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    rows = store.connection.execute(
        """
        SELECT goal_id, state_version, snapshot_json, updated_at
        FROM goals WHERE scope_key = ? ORDER BY updated_at DESC, goal_id
        """,
        (args.scope_key,),
    ).fetchall()
    return {
        "ok": True,
        "scope_key": args.scope_key,
        "goals": [
            {
                "goal_id": row["goal_id"],
                "state_version": row["state_version"],
                "goal_status": json.loads(row["snapshot_json"])["goal_status"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ],
    }


def export_resume(store: StateStore, args: argparse.Namespace) -> dict[str, object]:
    bundle = show(store, args)
    bundle["derived_view"] = True
    scope_digest = hashlib.sha256(args.scope_key.encode("utf-8")).hexdigest()[:16]
    goal_digest = hashlib.sha256(args.goal_id.encode("utf-8")).hexdigest()[:16]
    default_output = (
        store.root / "exports" / scope_digest / goal_digest / "resume.json"
    )
    output = Path(args.output).expanduser().resolve() if args.output else default_output
    harden_directory(output.parent)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".resume.",
        suffix=".tmp",
        dir=str(output.parent),
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(bundle, handle, ensure_ascii=False, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        harden_file(temporary)
        os.replace(str(temporary), str(output))
        harden_file(output)
    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise
    return {
        "ok": True,
        "scope_key": args.scope_key,
        "goal_id": args.goal_id,
        "state_version": bundle["state_version"],
        "output": str(output),
        "derived_view": True,
    }


def add_identity_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--scope-key", required=True)
    parser.add_argument("--goal-id", required=True)


def add_lease_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--coordinator-id", required=True)
    parser.add_argument("--lease-epoch", required=True, type=int)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Persist accepted handoffs and recover delivery state."
    )
    parser.add_argument(
        "--state-root",
        required=True,
        help="Explicit writable runtime root.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    handoff_accept_parser = subparsers.add_parser("handoff-accept")
    handoff_accept_parser.add_argument("--scope-key", required=True)
    handoff_accept_parser.add_argument("--handoff-id", required=True)
    handoff_accept_parser.add_argument("--requirement-id", required=True)
    handoff_accept_parser.add_argument("--revision", required=True, type=int)
    handoff_accept_parser.add_argument("--payload-digest", required=True)
    handoff_accept_parser.add_argument("--goal-id", required=True)
    handoff_accept_parser.add_argument("--receiver-id", required=True)
    handoff_accept_parser.add_argument("--feedback-id")
    handoff_accept_parser.add_argument("--feedback-revision", type=int)
    handoff_accept_parser.add_argument("--feedback-payload-digest")
    handoff_accept_parser.add_argument("--selected-option")
    handoff_accept_parser.add_argument("--scope-contract-digest")
    handoff_accept_parser.set_defaults(handler=semantic_handoff_accept)

    goal_init_parser = subparsers.add_parser("goal-init")
    add_identity_arguments(goal_init_parser)
    goal_init_parser.add_argument("--coordinator-id", required=True)
    goal_init_parser.add_argument("--objective", required=True)
    goal_init_parser.add_argument("--scope", action="append", required=True)
    goal_init_parser.add_argument("--non-goal", action="append", default=[])
    goal_init_parser.add_argument(
        "--completion-evidence",
        action="append",
        required=True,
    )
    goal_init_parser.add_argument(
        "--stop-condition",
        action="append",
        required=True,
    )
    goal_init_parser.add_argument("--scope-contract", required=True)
    goal_init_parser.add_argument("--requirement-id", required=True)
    goal_init_parser.add_argument(
        "--requirement-revision",
        required=True,
        type=int,
    )
    goal_init_parser.add_argument(
        "--requirement-payload-digest",
        required=True,
    )
    goal_init_parser.add_argument("--execution-lease", required=True)
    goal_init_parser.add_argument(
        "--writer-policy",
        choices=sorted(COORDINATOR_WRITER_POLICIES),
        required=True,
    )
    goal_init_parser.add_argument(
        "--review-policy",
        choices=("not-required", "coordinator"),
        required=True,
    )
    goal_init_parser.add_argument(
        "--topology",
        choices=("direct", "single-worker", "multi-worker"),
        default="single-worker",
    )
    goal_init_parser.add_argument("--max-total-workers", type=int)
    goal_init_parser.add_argument("--max-active-workers", type=int)
    goal_init_parser.add_argument("--queue-scope-key")
    goal_init_parser.add_argument("--queue-item-id")
    goal_init_parser.add_argument("--queue-input-version")
    goal_init_parser.add_argument("--handoff-id")
    goal_init_parser.add_argument("--lease-seconds", type=int, default=900)
    goal_init_parser.set_defaults(handler=goal_init)

    dispatch_begin_parser = subparsers.add_parser("dispatch-begin")
    add_identity_arguments(dispatch_begin_parser)
    dispatch_begin_parser.add_argument("--coordinator-id", required=True)
    dispatch_begin_parser.add_argument("--work-item-id", required=True)
    dispatch_begin_parser.add_argument("--attempt-id", required=True)
    dispatch_begin_parser.add_argument("--worker-id", required=True)
    dispatch_begin_parser.add_argument("--task-handle", required=True)
    dispatch_begin_parser.add_argument(
        "--surface",
        choices=(
            "current",
            "subagent",
            "existing-task",
            "new-user-visible-task",
        ),
        required=True,
    )
    dispatch_begin_parser.add_argument("--input-version", required=True)
    dispatch_begin_parser.add_argument("--effect-id", required=True)
    dispatch_begin_parser.add_argument("--cycle-id", required=True)
    dispatch_begin_parser.add_argument("--effect-class", required=True)
    dispatch_begin_parser.add_argument(
        "--request-reservation",
        type=int,
        default=1,
    )
    dispatch_begin_parser.add_argument("--token-reservation", type=int)
    dispatch_begin_parser.add_argument(
        "--requested-model",
        default="host-default",
    )
    dispatch_begin_parser.add_argument(
        "--requested-reasoning-effort",
        default="host-default",
    )
    dispatch_begin_parser.add_argument("--role", default="writer")
    dispatch_begin_parser.add_argument("--gap-id")
    dispatch_begin_parser.add_argument("--deliverable", action="append", default=[])
    dispatch_begin_parser.add_argument("--verification", action="append", default=[])
    dispatch_begin_parser.add_argument("--claim", action="append", default=[])
    dispatch_begin_parser.set_defaults(handler=semantic_dispatch_begin)

    dispatch_ack_parser = subparsers.add_parser("dispatch-ack")
    add_identity_arguments(dispatch_ack_parser)
    dispatch_ack_parser.add_argument("--coordinator-id", required=True)
    dispatch_ack_parser.add_argument("--effect-id", required=True)
    dispatch_ack_parser.add_argument("--task-handle", required=True)
    dispatch_ack_parser.set_defaults(handler=semantic_dispatch_ack)

    handback_parser = subparsers.add_parser("handback-accept")
    add_identity_arguments(handback_parser)
    handback_parser.add_argument("--coordinator-id", required=True)
    handback_parser.add_argument("--effect-id", required=True)
    handback_parser.add_argument(
        "--outcome",
        choices=("completed", "failed"),
        required=True,
    )
    handback_parser.add_argument("--candidate-identity")
    handback_parser.add_argument("--artifact-ref", action="append", default=[])
    handback_parser.add_argument("--usage", action="append", default=[])
    handback_parser.set_defaults(handler=semantic_handback_accept)

    work_accept_parser = subparsers.add_parser("work-accept")
    add_identity_arguments(work_accept_parser)
    work_accept_parser.add_argument("--coordinator-id", required=True)
    work_accept_parser.add_argument("--effect-id", required=True)
    work_accept_parser.add_argument(
        "--verification",
        action="append",
        required=True,
    )
    work_accept_parser.add_argument(
        "--review-decision",
        choices=("approved", "not-required"),
        required=True,
    )
    work_accept_parser.add_argument("--reviewer-surface")
    work_accept_parser.set_defaults(handler=semantic_work_accept)

    cycle_close_parser = subparsers.add_parser("cycle-close")
    add_identity_arguments(cycle_close_parser)
    cycle_close_parser.add_argument("--coordinator-id", required=True)
    cycle_close_parser.add_argument("--cycle-id", required=True)
    cycle_close_parser.add_argument(
        "--terminal-state",
        choices=sorted(CYCLE_TERMINAL_STATES),
        required=True,
    )
    cycle_close_parser.add_argument(
        "--new-candidate-identity",
        action="append",
        default=[],
    )
    cycle_close_parser.add_argument(
        "--new-evidence-id",
        action="append",
        default=[],
    )
    cycle_close_parser.add_argument(
        "--new-decision-id",
        action="append",
        default=[],
    )
    cycle_close_parser.add_argument(
        "--closed-risk-id",
        action="append",
        default=[],
    )
    cycle_close_parser.add_argument(
        "--terminal-work-item-id",
        action="append",
        default=[],
    )
    cycle_close_parser.add_argument(
        "--new-executable-unblock-path",
        action="append",
        default=[],
    )
    cycle_close_parser.set_defaults(handler=semantic_cycle_close)

    decision_open_parser = subparsers.add_parser("decision-open")
    add_identity_arguments(decision_open_parser)
    decision_open_parser.add_argument("--coordinator-id", required=True)
    decision_open_parser.add_argument(
        "--decision-class",
        choices=("delivery-human-gated", "product-impacting"),
        required=True,
    )
    decision_open_parser.add_argument("--decision-key", required=True)
    decision_open_parser.add_argument(
        "--decision-revision",
        type=int,
        required=True,
    )
    decision_open_parser.add_argument(
        "--decision-payload-digest",
        required=True,
    )
    decision_open_parser.add_argument("--input-version", required=True)
    decision_open_parser.add_argument(
        "--affected-work-item",
        action="append",
        required=True,
    )
    decision_open_parser.add_argument("--authorized-effect", required=True)
    decision_open_parser.add_argument(
        "--option",
        action="append",
        required=True,
    )
    decision_open_parser.set_defaults(handler=semantic_decision_open)

    decision_resolve_parser = subparsers.add_parser("decision-resolve")
    add_identity_arguments(decision_resolve_parser)
    decision_resolve_parser.add_argument("--coordinator-id", required=True)
    decision_resolve_parser.add_argument(
        "--decision-class",
        choices=("delivery-human-gated", "product-impacting"),
        required=True,
    )
    decision_resolve_parser.add_argument("--decision-key", required=True)
    decision_resolve_parser.add_argument(
        "--decision-revision",
        type=int,
        required=True,
    )
    decision_resolve_parser.add_argument(
        "--decision-payload-digest",
        required=True,
    )
    decision_resolve_parser.add_argument("--input-version", required=True)
    decision_resolve_parser.add_argument("--selected-option", required=True)
    decision_resolve_parser.add_argument(
        "--resolution-source",
        choices=("user-explicit", "product-handoff"),
        required=True,
    )
    decision_resolve_parser.add_argument("--resolution-receipt-id")
    decision_resolve_parser.set_defaults(handler=semantic_decision_resolve)

    execution_revoke_parser = subparsers.add_parser(
        "execution-lease-revoke"
    )
    add_identity_arguments(execution_revoke_parser)
    execution_revoke_parser.add_argument("--coordinator-id", required=True)
    execution_revoke_parser.add_argument("--reason", required=True)
    execution_revoke_parser.set_defaults(
        handler=semantic_execution_lease_revoke
    )

    continuation_parser = subparsers.add_parser("continuation-scan")
    add_identity_arguments(continuation_parser)
    continuation_parser.add_argument("--coordinator-id", required=True)
    continuation_parser.add_argument("--scan-id", required=True)
    continuation_parser.add_argument("--material-event", required=True)
    continuation_parser.add_argument("--input-version", required=True)
    continuation_parser.add_argument("--gap", action="append", default=[])
    continuation_parser.set_defaults(handler=semantic_continuation_scan)

    wait_ready_parser = subparsers.add_parser("wait-ready")
    add_identity_arguments(wait_ready_parser)
    wait_ready_parser.add_argument("--coordinator-id", required=True)
    wait_ready_parser.add_argument("--scan-id", required=True)
    wait_ready_parser.set_defaults(handler=semantic_wait_ready)

    goal_complete_parser = subparsers.add_parser("goal-complete")
    add_identity_arguments(goal_complete_parser)
    goal_complete_parser.add_argument("--coordinator-id", required=True)
    goal_complete_parser.set_defaults(handler=semantic_goal_complete)

    init_parser = subparsers.add_parser("init-goal")
    add_identity_arguments(init_parser)
    init_parser.add_argument("--coordinator-id", required=True)
    init_parser.add_argument("--lease-seconds", type=int, default=900)
    init_parser.add_argument("--handoff-id")
    init_parser.add_argument("--snapshot", required=True)
    init_parser.set_defaults(handler=init_goal)

    bootstrap_parser = subparsers.add_parser("bootstrap-goal")
    add_identity_arguments(bootstrap_parser)
    bootstrap_parser.add_argument("--coordinator-id", required=True)
    bootstrap_parser.add_argument("--lease-seconds", type=int, default=900)
    bootstrap_parser.add_argument("--handoff-id")
    bootstrap_parser.add_argument("--snapshot", required=True)
    bootstrap_parser.set_defaults(handler=bootstrap_goal)

    acquire_parser = subparsers.add_parser("acquire-lease")
    add_identity_arguments(acquire_parser)
    acquire_parser.add_argument("--coordinator-id", required=True)
    acquire_parser.add_argument("--lease-seconds", type=int, default=900)
    acquire_parser.set_defaults(handler=acquire_lease)

    renew_parser = subparsers.add_parser("renew-lease")
    add_identity_arguments(renew_parser)
    add_lease_arguments(renew_parser)
    renew_parser.add_argument("--lease-seconds", type=int, default=900)
    renew_parser.set_defaults(handler=renew_lease)

    release_parser = subparsers.add_parser("release-lease")
    add_identity_arguments(release_parser)
    add_lease_arguments(release_parser)
    release_parser.set_defaults(handler=release_lease)

    checkpoint_parser = subparsers.add_parser("checkpoint")
    add_identity_arguments(checkpoint_parser)
    add_lease_arguments(checkpoint_parser)
    checkpoint_parser.add_argument("--expected-version", required=True, type=int)
    checkpoint_parser.add_argument("--event-type", required=True)
    checkpoint_parser.add_argument("--event", required=True)
    checkpoint_parser.add_argument("--snapshot", required=True)
    checkpoint_parser.set_defaults(handler=checkpoint)

    dispatch_parser = subparsers.add_parser("assert-dispatchable")
    add_identity_arguments(dispatch_parser)
    add_lease_arguments(dispatch_parser)
    dispatch_parser.add_argument("--expected-version", required=True, type=int)
    dispatch_parser.add_argument("--effect-id", required=True)
    dispatch_parser.set_defaults(handler=assert_dispatchable)

    show_parser = subparsers.add_parser("show")
    add_identity_arguments(show_parser)
    show_parser.set_defaults(handler=show)

    list_parser = subparsers.add_parser("list-goals")
    list_parser.add_argument("--scope-key", required=True)
    list_parser.set_defaults(handler=list_goals)

    export_parser = subparsers.add_parser("export-resume")
    add_identity_arguments(export_parser)
    export_parser.add_argument("--output")
    export_parser.set_defaults(handler=export_resume)
    return parser


def validate_cli_args(args: argparse.Namespace) -> None:
    for name in (
        "scope_key",
        "goal_id",
        "coordinator_id",
        "work_item_id",
        "attempt_id",
        "worker_id",
        "task_handle",
        "input_version",
        "effect_id",
        "candidate_identity",
        "reviewer_surface",
        "queue_scope_key",
        "queue_item_id",
        "queue_input_version",
        "handoff_id",
        "requirement_id",
        "requirement_payload_digest",
        "payload_digest",
        "receiver_id",
        "feedback_id",
        "feedback_payload_digest",
        "selected_option",
        "scope_contract_digest",
        "cycle_id",
        "effect_class",
        "requested_model",
        "requested_reasoning_effort",
        "decision_key",
        "decision_payload_digest",
        "authorized_effect",
        "resolution_receipt_id",
    ):
        value = getattr(args, name, None)
        if value is not None:
            validate_identifier(name, value)
    lease_seconds = getattr(args, "lease_seconds", None)
    if lease_seconds is not None and not 1 <= lease_seconds <= 86400:
        raise StateError(
            "INVALID_ARGUMENT",
            "lease-seconds must be between 1 and 86400",
        )
    lease_epoch = getattr(args, "lease_epoch", None)
    if lease_epoch is not None and lease_epoch < 1:
        raise StateError("INVALID_ARGUMENT", "lease-epoch must be positive")
    expected_version = getattr(args, "expected_version", None)
    if expected_version is not None and expected_version < 1:
        raise StateError("INVALID_ARGUMENT", "expected-version must be positive")
    max_total_workers = getattr(args, "max_total_workers", None)
    max_active_workers = getattr(args, "max_active_workers", None)
    if max_total_workers is not None and max_total_workers < 1:
        raise StateError("INVALID_ARGUMENT", "max-total-workers must be positive")
    if max_active_workers is not None and max_active_workers < 1:
        raise StateError("INVALID_ARGUMENT", "max-active-workers must be positive")
    if (
        max_total_workers is not None
        and max_active_workers is not None
        and max_active_workers > max_total_workers
    ):
        raise StateError(
            "INVALID_ARGUMENT",
            "max-active-workers cannot exceed max-total-workers",
        )
    retry_budget = getattr(args, "retry_budget", None)
    if retry_budget is not None and retry_budget < 0:
        raise StateError("INVALID_ARGUMENT", "retry-budget cannot be negative")
    revision = getattr(args, "revision", None)
    if revision is not None and revision < 1:
        raise StateError("INVALID_ARGUMENT", "revision must be positive")
    requirement_revision = getattr(args, "requirement_revision", None)
    if requirement_revision is not None and requirement_revision < 1:
        raise StateError(
            "INVALID_ARGUMENT",
            "requirement-revision must be positive",
        )
    feedback_revision = getattr(args, "feedback_revision", None)
    if feedback_revision is not None and feedback_revision < 1:
        raise StateError(
            "INVALID_ARGUMENT",
            "feedback-revision must be positive",
        )
    decision_revision = getattr(args, "decision_revision", None)
    if decision_revision is not None and decision_revision < 1:
        raise StateError(
            "INVALID_ARGUMENT",
            "decision-revision must be positive",
        )
    request_reservation = getattr(args, "request_reservation", None)
    if request_reservation is not None and request_reservation < 1:
        raise StateError(
            "INVALID_ARGUMENT",
            "request-reservation must be positive",
        )
    token_reservation = getattr(args, "token_reservation", None)
    if token_reservation is not None and token_reservation < 1:
        raise StateError(
            "INVALID_ARGUMENT",
            "token-reservation must be positive",
        )
    if getattr(args, "handler", None) is semantic_handoff_accept:
        feedback_binding = (
            getattr(args, "feedback_id", None),
            feedback_revision,
            getattr(args, "feedback_payload_digest", None),
            getattr(args, "selected_option", None),
        )
        if any(value is not None for value in feedback_binding) and not all(
            value is not None for value in feedback_binding
        ):
            raise StateError(
                "INVALID_ARGUMENT",
                "feedback-id, feedback-revision, feedback-payload-digest, and "
                "selected-option must be supplied together",
            )
    queue_bindings = (
        getattr(args, "queue_scope_key", None),
        getattr(args, "queue_item_id", None),
        getattr(args, "queue_input_version", None),
    )
    if any(value is not None for value in queue_bindings) and not all(queue_bindings):
        raise StateError(
            "INVALID_ARGUMENT",
            "queue-scope-key, queue-item-id, and queue-input-version "
            "must be supplied together",
        )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        validate_cli_args(args)
        root = state_root_from_args(args.state_root)
        store = StateStore(root)
        try:
            result = args.handler(store, args)
        finally:
            store.close()
        print(canonical_json(result))
        return 0
    except StateError as error:
        print(
            canonical_json(
                {"ok": False, "error": error.code, "message": error.message}
            ),
            file=sys.stderr,
        )
        return error.exit_code
    except (OSError, sqlite3.Error) as error:
        print(
            canonical_json(
                {"ok": False, "error": "STATE_IO_ERROR", "message": str(error)}
            ),
            file=sys.stderr,
        )
        return 5


if __name__ == "__main__":
    raise SystemExit(main())
