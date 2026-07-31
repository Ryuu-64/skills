from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (
    REPO_ROOT
    / "delivery-partner"
    / "scripts"
    / "delivery_state.py"
)
CODEX_ADAPTER = (
    REPO_ROOT
    / "delivery-partner"
    / "scripts"
    / "adapters"
    / "codex"
    / "delivery_state.py"
)
sys.path.insert(0, str(SCRIPT.parent))
from bounded_execution import contract_digest


def snapshot(**overrides: object) -> dict[str, object]:
    scope_contract = {
        "schema_version": 1,
        "kind": "product_scope",
        "scope_id": "scope-ilease",
        "scope_kind": "engineering",
        "engineering_root": "repo:ilease",
        "module_root": None,
        "parent_scope_id": None,
        "allowed_paths": ["skill"],
        "external_dependencies": [],
        "scope_version": "scope-v1",
    }
    requirement_ref = {
        "requirement_id": "PRODUCT-001",
        "revision": 3,
        "payload_digest": "sha256:" + ("a" * 64),
    }
    execution_lease_contract = {
        "schema_version": 1,
        "kind": "execution_lease",
        "lease_id": "LEASE-1",
        "goal_id": "GOAL-1",
        "scope_ref": {
            "scope_id": scope_contract["scope_id"],
            "scope_version": scope_contract["scope_version"],
            "contract_digest": contract_digest(scope_contract),
        },
        "requirement_ref": requirement_ref,
        "baseline_ref": "sha256:baseline",
        "expires_at": "2999-01-01T00:00:00Z",
        "budget": {
            "max_cycles": 4,
            "max_total_workers": 2,
            "max_active_workers": 1,
            "max_total_attempts": 4,
            "max_attempts_per_work_item": 2,
            "max_review_attempts": 1,
            "max_wall_time_seconds": 3600,
            "max_requests": None,
            "max_total_tokens": None,
        },
        "allowed_effects": ["dispatch"],
        "forbidden_effects": ["destructive"],
        "stop_conditions": ["authority missing"],
        "status": "active",
    }
    value: dict[str, object] = {
        "schema_version": 3,
        "goal_status": "running",
        "goal_contract": {
            "goal_id": "GOAL-1",
            "objective": "Ship a recoverable coordinator",
            "scope": ["skill"],
            "non_goals": ["project tracker"],
            "completion_evidence": ["tests"],
            "stop_conditions": ["authority missing"],
        },
        "topology": {
            "kind": "single-worker",
            "max_total_workers": 2,
            "max_active_workers": 1,
            "state_backend": "local-sqlite",
            "dispatch_frozen": False,
        },
        "work_items": [],
        "attempts": [],
        "claims": [],
        "external_effects": [],
        "reviews": [],
        "budget": {"retry_remaining": 1, "no_progress_count": 0},
        "artifacts": [],
        "blockers": [],
        "pending_reconciliation": [],
        "coordinator_writer_policy": "direct-eligible",
        "scope_deviations": [],
        "completion_gaps": [],
        "continuation_scan": None,
        "scope_contract": scope_contract,
        "accepted_requirement_ref": requirement_ref,
        "execution_lease": {
            "contract": execution_lease_contract,
            "runtime_status": "active",
            "started_at": 0.0,
            "revoked_reason": None,
        },
        "cycles": [],
        "usage_records": [],
        "pending_decisions": [],
        "cancellation_intents": [],
    }
    value.update(overrides)
    return value


def bootstrap_snapshot(
    *,
    goal_id: str = "GOAL-1",
    **overrides: object,
) -> dict[str, object]:
    value = snapshot(
        topology={
            "kind": "single-worker",
            "max_total_workers": 2,
            "max_active_workers": 1,
            "state_backend": "local-sqlite",
            "dispatch_frozen": True,
            "bootstrap": {
                "mode": "reconstructed",
                "history_complete": False,
            },
        },
        pending_reconciliation=[
            {
                "reconciliation_id": "RECON-1",
                "reason": "pre-persistence coordinator activity",
            }
        ],
    )
    value.update(overrides)
    value["goal_contract"] = dict(value["goal_contract"])
    value["goal_contract"]["goal_id"] = goal_id
    execution_lease = value.get("execution_lease")
    if isinstance(execution_lease, dict):
        execution_lease = dict(execution_lease)
        execution_lease["contract"] = dict(execution_lease["contract"])
        execution_lease["contract"]["goal_id"] = goal_id
        value["execution_lease"] = execution_lease
    return value


def lease_less_recovery_snapshot(
    *,
    goal_id: str = "GOAL-1",
    **overrides: object,
) -> dict[str, object]:
    value = bootstrap_snapshot(
        goal_id=goal_id,
        scope_contract=None,
        accepted_requirement_ref=None,
        execution_lease=None,
        pending_reconciliation=[
            {
                "reconciliation_id": "RECON-1",
                "reason": "pre-persistence coordinator activity",
            },
            {
                "reconciliation_id": "RECON-LEASE",
                "reason": "execution-lease-required",
            },
        ],
    )
    value.update(overrides)
    return value


class StateCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="orchestrator state ")
        self.state_root = Path(self.temp_dir.name) / "状态 root"
        self.snapshot_path = Path(self.temp_dir.name) / "snapshot.json"
        self.snapshot_path.write_text(
            json.dumps(snapshot(), ensure_ascii=False),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def run_cli(
        self,
        *args: str,
        expected_exit: int = 0,
        env: dict[str, str] | None = None,
    ) -> dict[str, object]:
        command = [
            sys.executable,
            str(SCRIPT),
            "--state-root",
            str(self.state_root),
            *args,
        ]
        result = subprocess.run(
            command,
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            expected_exit,
            msg=f"stdout={result.stdout}\nstderr={result.stderr}",
        )
        stream = result.stdout if result.stdout.strip() else result.stderr
        return json.loads(stream)

    def init_goal(
        self,
        *,
        scope_key: str = "repo:ilease",
        goal_id: str = "GOAL-1",
        coordinator_id: str = "coord-a",
        handoff_id: str | None = None,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        template = json.loads(self.snapshot_path.read_text(encoding="utf-8"))
        scope_contract = dict(template["scope_contract"])
        scope_contract["engineering_root"] = scope_key
        requirement_ref = dict(template["accepted_requirement_ref"])
        execution_lease = dict(template["execution_lease"]["contract"])
        execution_lease["goal_id"] = goal_id
        execution_lease["scope_ref"] = {
            "scope_id": scope_contract["scope_id"],
            "scope_version": scope_contract["scope_version"],
            "contract_digest": contract_digest(scope_contract),
        }
        execution_lease["requirement_ref"] = requirement_ref
        scope_path = self.write_snapshot(
            scope_contract,
            f"{goal_id}-scope.json",
        )
        lease_path = self.write_snapshot(
            execution_lease,
            f"{goal_id}-lease.json",
        )
        goal_contract = template["goal_contract"]
        topology = template["topology"]
        arguments = [
            "goal-init",
            "--scope-key",
            scope_key,
            "--goal-id",
            goal_id,
            "--coordinator-id",
            coordinator_id,
            "--objective",
            str(goal_contract["objective"]),
            "--scope",
            str(goal_contract["scope"][0]),
            "--completion-evidence",
            str(goal_contract["completion_evidence"][0]),
            "--stop-condition",
            str(goal_contract["stop_conditions"][0]),
            "--scope-contract",
            str(scope_path),
            "--requirement-id",
            str(requirement_ref["requirement_id"]),
            "--requirement-revision",
            str(requirement_ref["revision"]),
            "--requirement-payload-digest",
            str(requirement_ref["payload_digest"]),
            "--execution-lease",
            str(lease_path),
            "--writer-policy",
            str(template["coordinator_writer_policy"]),
            "--review-policy",
            "not-required",
            "--topology",
            str(topology["kind"]),
            "--max-total-workers",
            str(topology["max_total_workers"]),
            "--max-active-workers",
            str(topology["max_active_workers"]),
            "--lease-seconds",
            "300",
        ]
        for non_goal in goal_contract["non_goals"]:
            arguments.extend(("--non-goal", str(non_goal)))
        if handoff_id is not None:
            arguments.extend(("--handoff-id", handoff_id))
        return self.run_cli(*arguments, expected_exit=expected_exit)

    def accept_handoff(
        self,
        *,
        goal_id: str = "GOAL-1",
        handoff_id: str = "HANDOFF-001",
        expected_exit: int = 0,
    ) -> dict[str, object]:
        return self.run_cli(
            "handoff-accept",
            "--scope-key",
            "repo:ilease",
            "--handoff-id",
            handoff_id,
            "--requirement-id",
            "PRODUCT-001",
            "--revision",
            "3",
            "--payload-digest",
            "sha256:" + ("a" * 64),
            "--goal-id",
            goal_id,
            "--receiver-id",
            "delivery-main",
            "--scope-contract-digest",
            contract_digest(snapshot()["scope_contract"]),
            expected_exit=expected_exit,
        )

    def write_snapshot(
        self,
        value: dict[str, object],
        name: str = "custom-snapshot.json",
    ) -> Path:
        path = Path(self.temp_dir.name) / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def test_init_show_and_list_are_restart_safe(self) -> None:
        created = self.init_goal()
        self.assertEqual(created["state_version"], 1)
        self.assertEqual(created["action"], "goal-init")

        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
        )
        self.assertEqual(shown["snapshot"]["goal_status"], "running")
        self.assertEqual(shown["lease"]["coordinator_id"], "coord-a")

        listed = self.run_cli("list-goals", "--scope-key", "repo:ilease")
        self.assertEqual([item["goal_id"] for item in listed["goals"]], ["GOAL-1"])

        database = self.state_root / "state.sqlite3"
        self.assertTrue(database.is_file())
        if os.name == "posix":
            self.assertEqual(database.stat().st_mode & 0o777, 0o600)

    def test_schema_one_snapshot_cannot_reopen_as_dispatchable_state(self) -> None:
        legacy = snapshot()
        legacy["schema_version"] = 1
        for key in (
            "completion_gaps",
            "continuation_scan",
            "scope_contract",
            "accepted_requirement_ref",
            "execution_lease",
            "cycles",
            "usage_records",
            "pending_decisions",
            "cancellation_intents",
        ):
            legacy.pop(key)
        legacy_path = self.write_snapshot(legacy, "legacy-snapshot.json")

        rejected = self.run_cli(
            "init-goal",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY",
            "--coordinator-id",
            "coord-a",
            "--snapshot",
            str(legacy_path),
            expected_exit=2,
        )
        self.assertEqual(rejected["error"], "INVALID_BOOTSTRAP")

    def test_handoff_cannot_retroactively_bind_existing_goal(self) -> None:
        self.init_goal()

        rejected = self.accept_handoff(expected_exit=6)

        self.assertEqual(rejected["error"], "GOAL_ALREADY_INITIALIZED")
        connection = sqlite3.connect(str(self.state_root / "state.sqlite3"))
        handoff_count = connection.execute(
            "SELECT COUNT(*) FROM delivery_handoffs"
        ).fetchone()[0]
        connection.close()
        self.assertEqual(handoff_count, 0)

    def test_advanced_init_requires_exact_reserved_handoff(self) -> None:
        self.accept_handoff()

        missing = self.init_goal(expected_exit=6)
        wrong = self.init_goal(handoff_id="HANDOFF-OTHER", expected_exit=6)
        created = self.init_goal(handoff_id="HANDOFF-001")

        self.assertEqual(missing["error"], "HANDOFF_REQUIRED")
        self.assertEqual(wrong["error"], "HANDOFF_REQUIRED")
        self.assertEqual(created["identity"]["goal_id"], "GOAL-1")

    def test_bootstrap_requires_exact_reserved_handoff(self) -> None:
        self.accept_handoff()
        bootstrap_path = self.write_snapshot(
            bootstrap_snapshot(),
            "reserved-bootstrap.json",
        )

        missing = self.run_cli(
            "bootstrap-goal",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--snapshot",
            str(bootstrap_path),
            expected_exit=6,
        )
        wrong = self.run_cli(
            "bootstrap-goal",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--handoff-id",
            "HANDOFF-OTHER",
            "--snapshot",
            str(bootstrap_path),
            expected_exit=6,
        )
        created = self.run_cli(
            "bootstrap-goal",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--handoff-id",
            "HANDOFF-001",
            "--snapshot",
            str(bootstrap_path),
        )

        self.assertEqual(missing["error"], "HANDOFF_REQUIRED")
        self.assertEqual(wrong["error"], "HANDOFF_REQUIRED")
        self.assertEqual(created["goal_id"], "GOAL-1")

    def test_checkpoint_cannot_mutate_bounded_runtime_or_append_event(self) -> None:
        self.init_goal()
        updated_snapshot = snapshot(goal_status="blocked")
        updated_path = Path(self.temp_dir.name) / "updated.json"
        updated_path.write_text(json.dumps(updated_snapshot), encoding="utf-8")
        event_path = Path(self.temp_dir.name) / "event.json"
        event_path.write_text(
            json.dumps({"blocker_id": "B-1", "owner": "user"}),
            encoding="utf-8",
        )

        rejected = self.run_cli(
            "checkpoint",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
            "--expected-version",
            "1",
            "--event-type",
            "blocked",
            "--event",
            str(event_path),
            "--snapshot",
            str(updated_path),
            expected_exit=6,
        )
        self.assertEqual(rejected["error"], "RAW_CHECKPOINT_FORBIDDEN")

        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
        )
        self.assertEqual(shown["state_version"], 1)
        self.assertEqual(shown["snapshot"]["goal_status"], "running")
        self.assertEqual(len(shown["events"]), 1)

    def test_checkpoint_requires_event_before_state_transition(self) -> None:
        self.init_goal()
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--state-root",
                str(self.state_root),
                "checkpoint",
                "--scope-key",
                "repo:ilease",
                "--goal-id",
                "GOAL-1",
                "--coordinator-id",
                "coord-a",
                "--lease-epoch",
                "1",
                "--expected-version",
                "1",
                "--event-type",
                "dispatch-intent",
                "--snapshot",
                str(self.snapshot_path),
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--event", result.stderr)

        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
        )
        self.assertEqual(shown["state_version"], 1)
        self.assertEqual(len(shown["events"]), 1)

    def test_lease_takeover_fences_previous_coordinator(self) -> None:
        self.init_goal()
        released = self.run_cli(
            "release-lease",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
        )
        self.assertTrue(released["released"])

        acquired = self.run_cli(
            "acquire-lease",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-b",
            "--lease-seconds",
            "300",
        )
        self.assertEqual(acquired["lease_epoch"], 2)

        fenced = self.run_cli(
            "checkpoint",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
            "--expected-version",
            "1",
            "--event-type",
            "late-write",
            "--event",
            str(self.snapshot_path),
            "--snapshot",
            str(self.snapshot_path),
            expected_exit=4,
        )
        self.assertEqual(fenced["error"], "FENCED")

    def test_active_lease_blocks_competing_coordinator(self) -> None:
        self.init_goal()
        blocked = self.run_cli(
            "acquire-lease",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-b",
            "--lease-seconds",
            "300",
            expected_exit=4,
        )
        self.assertEqual(blocked["error"], "LEASE_HELD")

    def test_unknown_schema_and_sensitive_fields_fail_closed(self) -> None:
        invalid_path = Path(self.temp_dir.name) / "invalid.json"
        invalid_path.write_text(
            json.dumps(snapshot(schema_version=4)),
            encoding="utf-8",
        )
        invalid = self.run_cli(
            "init-goal",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--snapshot",
            str(invalid_path),
            expected_exit=2,
        )
        self.assertEqual(invalid["error"], "INVALID_SNAPSHOT")

        sensitive_path = Path(self.temp_dir.name) / "sensitive.json"
        sensitive_path.write_text(
            json.dumps(snapshot(raw_prompt="do not persist this")),
            encoding="utf-8",
        )
        sensitive = self.run_cli(
            "init-goal",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-2",
            "--coordinator-id",
            "coord-a",
            "--snapshot",
            str(sensitive_path),
            expected_exit=2,
        )
        self.assertEqual(sensitive["error"], "INVALID_SNAPSHOT")

    def test_new_snapshot_requires_explicit_writer_policy(self) -> None:
        legacy = snapshot()
        legacy.pop("coordinator_writer_policy")
        legacy.pop("scope_deviations")
        path = self.write_snapshot(legacy, "legacy-snapshot.json")
        result = self.run_cli(
            "init-goal",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY",
            "--coordinator-id",
            "coord-a",
            "--snapshot",
            str(path),
            expected_exit=2,
        )
        self.assertEqual(result["error"], "INVALID_SNAPSHOT")

    def test_same_goal_id_is_isolated_by_scope(self) -> None:
        self.init_goal(scope_key="repo:first")
        self.init_goal(scope_key="repo:second")
        first = self.run_cli("list-goals", "--scope-key", "repo:first")
        second = self.run_cli("list-goals", "--scope-key", "repo:second")
        self.assertEqual(len(first["goals"]), 1)
        self.assertEqual(len(second["goals"]), 1)

    def test_resume_export_is_a_derived_atomic_view(self) -> None:
        self.init_goal()
        exported = self.run_cli(
            "export-resume",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
        )
        output_path = Path(exported["output"])
        self.assertTrue(output_path.is_file())
        bundle = json.loads(output_path.read_text(encoding="utf-8"))
        self.assertEqual(bundle["state_version"], 1)
        self.assertEqual(bundle["snapshot"]["goal_status"], "running")
        self.assertTrue(bundle["derived_view"])
        if os.name == "posix":
            self.assertEqual(output_path.stat().st_mode & 0o777, 0o600)

    def test_core_cli_requires_explicit_state_root(self) -> None:
        env = os.environ.copy()
        env["CODEX_HOME"] = str(self.state_root.parent / "codex-home")
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "list-goals",
                "--scope-key",
                "repo:ilease",
            ],
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--state-root", result.stderr)
        self.assertFalse((Path(env["CODEX_HOME"]) / "orchestrator").exists())

    def test_codex_adapter_owns_codex_home_default(self) -> None:
        codex_home = self.state_root.parent / "codex-home"
        env = os.environ.copy()
        env["CODEX_HOME"] = str(codex_home)
        result = subprocess.run(
            [
                sys.executable,
                str(CODEX_ADAPTER),
                "list-goals",
                "--scope-key",
                "repo:ilease",
            ],
            cwd=REPO_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout={result.stdout}\nstderr={result.stderr}",
        )
        self.assertTrue(json.loads(result.stdout)["ok"])
        self.assertTrue((codex_home / "orchestrator").is_dir())

    def test_snapshot_can_be_read_from_stdin_without_workspace_helper_file(
        self,
    ) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--state-root",
                str(self.state_root),
                "init-goal",
                "--scope-key",
                "repo:stdin",
                "--goal-id",
                "GOAL-STDIN",
                "--coordinator-id",
                "coord-a",
                "--snapshot",
                "-",
            ],
            cwd=REPO_ROOT,
            input=json.dumps(
                lease_less_recovery_snapshot(goal_id="GOAL-STDIN")
            ),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(json.loads(result.stdout)["state_version"], 1)

    def test_unknown_database_schema_fails_without_creating_current_tables(
        self,
    ) -> None:
        self.state_root.mkdir(parents=True)
        database = self.state_root / "state.sqlite3"
        connection = sqlite3.connect(database)
        connection.execute(
            "CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO metadata(key, value) VALUES('schema_version', '99')"
        )
        connection.commit()
        connection.close()

        result = self.run_cli(
            "list-goals",
            "--scope-key",
            "repo:ilease",
            expected_exit=2,
        )
        self.assertEqual(result["error"], "DATABASE_SCHEMA_UNSUPPORTED")

        connection = sqlite3.connect(database)
        tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                """
            )
        }
        connection.close()
        self.assertEqual(tables, {"metadata"})

    def test_existing_v1_database_upgrades_before_normal_work(self) -> None:
        self.init_goal()
        connection = sqlite3.connect(str(self.state_root / "state.sqlite3"))
        stored = json.loads(
            connection.execute("SELECT snapshot_json FROM goals").fetchone()[0]
        )
        stored["schema_version"] = 1
        stored.pop("coordinator_writer_policy")
        stored.pop("scope_deviations")
        stored.pop("completion_gaps")
        stored.pop("continuation_scan")
        for key in (
            "scope_contract",
            "accepted_requirement_ref",
            "execution_lease",
            "cycles",
            "usage_records",
            "pending_decisions",
            "cancellation_intents",
        ):
            stored.pop(key)
        connection.execute(
            "UPDATE goals SET snapshot_json = ?",
            (json.dumps(stored),),
        )
        connection.execute(
            "UPDATE metadata SET value = '1' WHERE key = 'schema_version'"
        )
        connection.execute("DROP TABLE dispatch_permits")
        connection.commit()
        connection.close()

        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
        )
        self.assertEqual(shown["state_version"], 1)
        self.assertEqual(shown["events"][0]["event_type"], "goal_initialized")
        self.assertEqual(
            shown["snapshot"]["coordinator_writer_policy"],
            "forbidden",
        )
        self.assertEqual(shown["snapshot"]["scope_deviations"], [])
        self.assertEqual(shown["snapshot"]["schema_version"], 3)
        self.assertEqual(shown["snapshot"]["completion_gaps"], [])
        self.assertIsNone(shown["snapshot"]["continuation_scan"])
        self.assertTrue(shown["snapshot"]["topology"]["dispatch_frozen"])
        self.assertIsNone(shown["snapshot"]["execution_lease"])
        self.assertEqual(
            shown["snapshot"]["pending_reconciliation"][0]["reason"],
            "execution-lease-required",
        )

        connection = sqlite3.connect(str(self.state_root / "state.sqlite3"))
        persisted = json.loads(
            connection.execute("SELECT snapshot_json FROM goals").fetchone()[0]
        )
        version = connection.execute(
            "SELECT value FROM metadata WHERE key = 'schema_version'"
        ).fetchone()[0]
        permit_table = connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name = 'dispatch_permits'
            """
        ).fetchone()
        handoff_table = connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name = 'delivery_handoffs'
            """
        ).fetchone()
        connection.close()
        self.assertEqual(persisted, shown["snapshot"])
        self.assertEqual(version, "4")
        self.assertEqual(permit_table, ("dispatch_permits",))
        self.assertEqual(handoff_table, ("delivery_handoffs",))

    def test_existing_v2_and_v3_databases_upgrade_to_v4(self) -> None:
        original_root = self.state_root
        try:
            for version in (2, 3):
                with self.subTest(version=version):
                    self.state_root = original_root / f"v{version}"
                    self.init_goal(
                        scope_key=f"repo:v{version}",
                        goal_id=f"GOAL-V{version}",
                    )
                    database = self.state_root / "state.sqlite3"
                    connection = sqlite3.connect(str(database))
                    connection.executescript(
                        """
                        ALTER TABLE delivery_handoffs
                            RENAME TO delivery_handoffs_v4;
                        CREATE TABLE delivery_handoffs (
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
                            PRIMARY KEY (scope_key, handoff_id),
                            UNIQUE (scope_key, goal_id)
                        );
                        DROP TABLE delivery_handoffs_v4;
                        """
                    )
                    connection.execute(
                        """
                        INSERT INTO delivery_handoffs(
                            scope_key, handoff_id, state_version,
                            requirement_id, revision, payload_digest,
                            goal_id, receiver_id, receipt_id, received_at
                        ) VALUES(?, ?, 1, ?, 1, ?, ?, ?, ?, ?)
                        """,
                        (
                            f"repo:v{version}",
                            f"HANDOFF-V{version}",
                            f"REQ-V{version}",
                            f"sha256:v{version}",
                            f"RESERVED-V{version}",
                            "delivery-old",
                            f"RECEIPT-V{version}",
                            "2026-07-31T00:00:00Z",
                        ),
                    )
                    connection.execute(
                        "UPDATE metadata SET value = ? "
                        "WHERE key = 'schema_version'",
                        (str(version),),
                    )
                    connection.commit()
                    connection.close()

                    shown = self.run_cli(
                        "show",
                        "--scope-key",
                        f"repo:v{version}",
                        "--goal-id",
                        f"GOAL-V{version}",
                    )
                    self.assertEqual(shown["snapshot"]["schema_version"], 3)
                    connection = sqlite3.connect(str(database))
                    migrated_version = connection.execute(
                        "SELECT value FROM metadata "
                        "WHERE key = 'schema_version'"
                    ).fetchone()[0]
                    columns = {
                        row[1]
                        for row in connection.execute(
                            "PRAGMA table_info(delivery_handoffs)"
                        )
                    }
                    preserved = connection.execute(
                        """
                        SELECT requirement_id, goal_id, receiver_id,
                               feedback_id, scope_contract_digest
                        FROM delivery_handoffs
                        WHERE scope_key = ? AND handoff_id = ?
                        """,
                        (f"repo:v{version}", f"HANDOFF-V{version}"),
                    ).fetchone()
                    connection.close()
                    self.assertEqual(migrated_version, "4")
                    self.assertTrue(
                        {
                            "feedback_id",
                            "feedback_revision",
                            "feedback_payload_digest",
                            "selected_option",
                            "scope_contract_digest",
                        }.issubset(columns)
                    )
                    self.assertEqual(
                        preserved,
                        (
                            f"REQ-V{version}",
                            f"RESERVED-V{version}",
                            "delivery-old",
                            None,
                            None,
                        ),
                    )
        finally:
            self.state_root = original_root

    def test_bootstrap_goal_records_reconstructed_frozen_state(self) -> None:
        path = self.write_snapshot(
            bootstrap_snapshot(goal_id="GOAL-LEGACY"),
            "bootstrap.json",
        )
        created = self.run_cli(
            "bootstrap-goal",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY",
            "--coordinator-id",
            "coord-recovery",
            "--lease-seconds",
            "300",
            "--snapshot",
            str(path),
        )
        self.assertEqual(created["state_version"], 1)
        self.assertTrue(created["dispatch_frozen"])
        self.assertFalse(created["history_complete"])

        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY",
        )
        self.assertEqual(shown["events"][0]["event_type"], "state_bootstrapped")
        self.assertEqual(
            shown["snapshot"]["topology"]["bootstrap"]["mode"],
            "reconstructed",
        )

    def test_bootstrap_goal_rejects_unfrozen_or_reconciled_snapshot(self) -> None:
        unfrozen = bootstrap_snapshot(goal_id="GOAL-LEGACY")
        unfrozen["topology"]["dispatch_frozen"] = False
        path = self.write_snapshot(unfrozen, "unfrozen.json")
        result = self.run_cli(
            "bootstrap-goal",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY",
            "--coordinator-id",
            "coord-recovery",
            "--snapshot",
            str(path),
            expected_exit=2,
        )
        self.assertEqual(result["error"], "INVALID_BOOTSTRAP")

        empty = bootstrap_snapshot(
            goal_id="GOAL-LEGACY-2",
            pending_reconciliation=[],
        )
        path = self.write_snapshot(empty, "empty-reconciliation.json")
        result = self.run_cli(
            "bootstrap-goal",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY-2",
            "--coordinator-id",
            "coord-recovery",
            "--snapshot",
            str(path),
            expected_exit=2,
        )
        self.assertEqual(result["error"], "INVALID_BOOTSTRAP")

    def test_init_goal_only_accepts_frozen_recovery_snapshot(self) -> None:
        active_path = self.write_snapshot(snapshot(), "active-raw-init.json")
        active = self.run_cli(
            "init-goal",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY",
            "--coordinator-id",
            "coord-recovery",
            "--snapshot",
            str(active_path),
            expected_exit=6,
        )
        self.assertEqual(active["error"], "SEMANTIC_GOAL_INIT_REQUIRED")

        recovery_path = self.write_snapshot(
            lease_less_recovery_snapshot(goal_id="GOAL-LEGACY"),
            "frozen-recovery.json",
        )
        recovered = self.run_cli(
            "init-goal",
            "--scope-key",
            "repo:legacy",
            "--goal-id",
            "GOAL-LEGACY",
            "--coordinator-id",
            "coord-recovery",
            "--snapshot",
            str(recovery_path),
        )
        self.assertTrue(recovered["dispatch_frozen"])
        self.assertFalse(recovered["history_complete"])

    def test_raw_recovery_rejects_goal_identity_mismatch_without_writes(
        self,
    ) -> None:
        mismatch_path = self.write_snapshot(
            lease_less_recovery_snapshot(goal_id="GOAL-IN-SNAPSHOT"),
            "goal-identity-mismatch.json",
        )
        rejected = self.run_cli(
            "init-goal",
            "--scope-key",
            "repo:identity",
            "--goal-id",
            "GOAL-IN-CLI",
            "--coordinator-id",
            "coord-recovery",
            "--snapshot",
            str(mismatch_path),
            expected_exit=6,
        )
        self.assertEqual(rejected["error"], "GOAL_IDENTITY_MISMATCH")
        connection = sqlite3.connect(str(self.state_root / "state.sqlite3"))
        counts = tuple(
            connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("goals", "events", "leases")
        )
        connection.close()
        self.assertEqual(counts, (0, 0, 0))

    def test_raw_dispatch_guard_rejects_bounded_goal_without_permit(self) -> None:
        self.init_goal()

        rejected = self.run_cli(
            "assert-dispatchable",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
            "--expected-version",
            "1",
            "--effect-id",
            "EFFECT-1",
            expected_exit=6,
        )
        self.assertEqual(rejected["error"], "RAW_DISPATCH_UNSUPPORTED")

        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
        )
        self.assertEqual(shown["dispatch_permits"], [])

    def test_raw_dispatch_guard_fails_closed_for_active_and_recovery_state(
        self,
    ) -> None:
        self.init_goal()
        active = self.run_cli(
            "assert-dispatchable",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
            "--expected-version",
            "1",
            "--effect-id",
            "EFFECT-1",
            expected_exit=6,
        )
        self.assertEqual(active["error"], "RAW_DISPATCH_UNSUPPORTED")

        recovery_path = self.write_snapshot(
            bootstrap_snapshot(goal_id="GOAL-RECOVERY"),
            "raw-guard-recovery.json",
        )
        self.run_cli(
            "bootstrap-goal",
            "--scope-key",
            "repo:recovery",
            "--goal-id",
            "GOAL-RECOVERY",
            "--coordinator-id",
            "coord-a",
            "--snapshot",
            str(recovery_path),
        )
        recovery = self.run_cli(
            "assert-dispatchable",
            "--scope-key",
            "repo:recovery",
            "--goal-id",
            "GOAL-RECOVERY",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
            "--expected-version",
            "1",
            "--effect-id",
            "EFFECT-1",
            expected_exit=6,
        )
        self.assertEqual(recovery["error"], "RAW_DISPATCH_UNSUPPORTED")
        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:recovery",
            "--goal-id",
            "GOAL-RECOVERY",
        )
        self.assertEqual(shown["dispatch_permits"], [])

    def test_dispatch_guard_rejects_stale_version_and_fenced_coordinator(
        self,
    ) -> None:
        with_intent = snapshot(
            external_effects=[{"effect_id": "EFFECT-1", "status": "intent"}]
        )
        self.snapshot_path.write_text(json.dumps(with_intent), encoding="utf-8")
        self.init_goal()

        stale = self.run_cli(
            "assert-dispatchable",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
            "--expected-version",
            "2",
            "--effect-id",
            "EFFECT-1",
            expected_exit=3,
        )
        self.assertEqual(stale["error"], "VERSION_CONFLICT")

        fenced = self.run_cli(
            "assert-dispatchable",
            "--scope-key",
            "repo:ilease",
            "--goal-id",
            "GOAL-1",
            "--coordinator-id",
            "coord-other",
            "--lease-epoch",
            "1",
            "--expected-version",
            "1",
            "--effect-id",
            "EFFECT-1",
            expected_exit=4,
        )
        self.assertEqual(fenced["error"], "FENCED")


if __name__ == "__main__":
    unittest.main()
