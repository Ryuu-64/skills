from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "delivery-partner" / "scripts" / "work_queue.py"


def item_text(
    *,
    readiness: str = "ready",
    priority: str = "normal",
    depends_on: tuple[str, ...] = (),
    outcome: str = "Ship the requested change.",
    evidence: str = "The scoped verification passes.",
) -> str:
    dependencies = json.dumps(list(depends_on), ensure_ascii=False)
    return (
        "---\n"
        f"readiness: {readiness}\n"
        f"priority: {priority}\n"
        f"depends_on: {dependencies}\n"
        "---\n\n"
        "# Outcome\n\n"
        f"{outcome}\n\n"
        "## Completion evidence\n\n"
        f"- {evidence}\n"
    )


class TaskQueueCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="task queue 状态 ")
        self.queue_root = Path(self.temp_dir.name) / "需求 queue"
        self.queue_root.mkdir()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write_item(self, item_id: str, **kwargs: object) -> Path:
        path = self.queue_root / f"{item_id}.task.md"
        path.write_text(item_text(**kwargs), encoding="utf-8")
        return path

    def run_cli(
        self,
        *args: str,
        expected_exit: int = 0,
        queue_root: Path | None = None,
        command: str = "select",
    ) -> dict[str, object]:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                command,
                "--queue-root",
                str(queue_root or self.queue_root),
                *args,
            ],
            cwd=REPO_ROOT,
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

    def test_identity_is_stable_and_matches_selection_scope(self) -> None:
        self.write_item("stable")

        identity = self.run_cli(command="identity")
        selection = self.run_cli()

        self.assertEqual(identity["scope_key"], selection["selection"]["scope_key"])
        self.assertEqual(identity["queue_root"], str(self.queue_root.resolve()))

    def test_pinned_ready_item_wins_over_unpinned_high_priority(self) -> None:
        self.write_item("urgent", priority="high")
        self.write_item("pinned", priority="low")
        (self.queue_root / "pinned-next.json").write_text(
            json.dumps(["pinned"]),
            encoding="utf-8",
        )

        result = self.run_cli()

        self.assertEqual(result["state"], "selected")
        self.assertEqual(result["selection"]["item_id"], "pinned")
        self.assertEqual(result["selection"]["selection_source"], "pinned")

    def test_unready_pinned_item_blocks_unpinned_fallback(self) -> None:
        self.write_item("pinned", readiness="needs_clarification")
        self.write_item("other", priority="high")
        (self.queue_root / "pinned-next.json").write_text(
            json.dumps(["pinned"]),
            encoding="utf-8",
        )

        result = self.run_cli()

        self.assertEqual(result["state"], "blocked")
        self.assertIsNone(result["selection"])
        self.assertIn("pinned_items_not_dispatchable", result["reasons"])

    def test_one_active_exact_version_blocks_new_selection(self) -> None:
        active_path = self.write_item("active")
        self.write_item("next", priority="high")
        digest = hashlib.sha256(active_path.read_bytes()).hexdigest()

        result = self.run_cli("--active-ref", f"active=sha256:{digest}")

        self.assertEqual(result["state"], "active")
        self.assertIsNone(result["selection"])
        self.assertEqual(result["active"]["item_id"], "active")

    def test_active_input_drift_requires_user_instead_of_switching(self) -> None:
        self.write_item("active", outcome="Changed after dispatch.")
        self.write_item("next", priority="high")

        result = self.run_cli("--active-ref", "active=sha256:" + ("0" * 64))

        self.assertEqual(result["state"], "needs_user")
        self.assertIsNone(result["selection"])
        self.assertIn("active_input_changed", result["reasons"])

    def test_completed_exact_version_is_skipped_but_changed_version_is_new(self) -> None:
        item_path = self.write_item("repeatable")
        digest = hashlib.sha256(item_path.read_bytes()).hexdigest()

        completed = self.run_cli(
            "--completed-ref",
            f"repeatable=sha256:{digest}",
        )
        self.assertEqual(completed["state"], "empty")

        item_path.write_text(
            item_text(outcome="A materially changed requested outcome."),
            encoding="utf-8",
        )
        changed = self.run_cli(
            "--completed-ref",
            f"repeatable=sha256:{digest}",
        )
        self.assertEqual(changed["state"], "selected")
        self.assertEqual(changed["selection"]["item_id"], "repeatable")
        self.assertNotEqual(changed["selection"]["input_version"], f"sha256:{digest}")

    def test_dependency_requires_completed_exact_item_version(self) -> None:
        dependency_path = self.write_item("foundation")
        self.write_item("followup", priority="high", depends_on=("foundation",))
        dependency_digest = hashlib.sha256(dependency_path.read_bytes()).hexdigest()

        blocked = self.run_cli("--active-ref", f"foundation=sha256:{dependency_digest}")
        self.assertEqual(blocked["state"], "active")

        ready = self.run_cli(
            "--completed-ref",
            f"foundation=sha256:{dependency_digest}",
        )
        self.assertEqual(ready["state"], "selected")
        self.assertEqual(ready["selection"]["item_id"], "followup")

    def test_invalid_ready_item_is_reported_and_not_selected(self) -> None:
        invalid = (
            "---\n"
            "readiness: ready\n"
            "priority: high\n"
            "depends_on: []\n"
            "---\n\n"
            "# Outcome\n\n"
            "Missing its evidence section.\n"
        )
        (self.queue_root / "invalid.task.md").write_text(
            invalid,
            encoding="utf-8",
        )
        self.write_item("valid", priority="normal")

        result = self.run_cli()

        self.assertEqual(result["state"], "selected")
        self.assertEqual(result["selection"]["item_id"], "valid")
        invalid_items = {
            item["item_id"]: item for item in result["items"] if not item["valid"]
        }
        self.assertIn("invalid", invalid_items)
        self.assertIn(
            "missing_completion_evidence",
            invalid_items["invalid"]["reasons"],
        )

    def test_multiple_active_items_fail_closed(self) -> None:
        first = self.write_item("first")
        second = self.write_item("second")
        first_digest = hashlib.sha256(first.read_bytes()).hexdigest()
        second_digest = hashlib.sha256(second.read_bytes()).hexdigest()

        result = self.run_cli(
            "--active-ref",
            f"first=sha256:{first_digest}",
            "--active-ref",
            f"second=sha256:{second_digest}",
        )

        self.assertEqual(result["state"], "blocked")
        self.assertIn("wip_limit_exceeded", result["reasons"])

    def test_unicode_space_path_is_read_only(self) -> None:
        item_path = self.write_item(
            "chinese-content",
            outcome="推进一个中文目标。",
            evidence="验证结果可独立检查。",
        )
        before = {
            path.name: (path.read_bytes(), path.stat().st_mtime_ns)
            for path in self.queue_root.iterdir()
        }

        result = self.run_cli()

        after = {
            path.name: (path.read_bytes(), path.stat().st_mtime_ns)
            for path in self.queue_root.iterdir()
        }
        self.assertEqual(result["state"], "selected")
        self.assertEqual(result["selection"]["path"], str(item_path.resolve()))
        self.assertEqual(before, after)

    def test_symlink_queue_root_is_rejected(self) -> None:
        link = Path(self.temp_dir.name) / "queue-link"
        link.symlink_to(self.queue_root, target_is_directory=True)

        result = self.run_cli(queue_root=link, expected_exit=2)

        self.assertEqual(result["error"], "UNSAFE_QUEUE_ROOT")

    def test_malformed_pinned_file_fails_closed(self) -> None:
        self.write_item("valid")
        (self.queue_root / "pinned-next.json").write_text(
            '{"not": "a list"}',
            encoding="utf-8",
        )

        result = self.run_cli(expected_exit=2)

        self.assertEqual(result["error"], "INVALID_PINNED_FILE")


if __name__ == "__main__":
    unittest.main()
