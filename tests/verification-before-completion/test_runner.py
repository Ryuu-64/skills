import tempfile
import unittest
from pathlib import Path

import importlib.util


RUNNER_PATH = (
    Path(__file__).resolve().parents[2]
    / "evals"
    / "verification-before-completion"
    / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("verification_before_completion_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
    def test_observed_target_read_detects_reference_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "sed -n '1,260p' /Users/me/.codex/skills/verification-before-completion/references/assertion-matrix.md",
                },
            }
        ]

        self.assertTrue(runner.observed_target_read(events, "verification-before-completion"))

    def test_observed_target_read_detects_windows_reference_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": r"Get-Content C:\Users\me\.codex\skills\verification-before-completion\references\assertion-matrix.md",
                },
            }
        ]

        self.assertTrue(runner.observed_target_read(events, "verification-before-completion"))

    def test_observed_target_read_ignores_adjacent_skill(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "sed -n '1,240p' /Users/me/.codex/skills/tdd/SKILL.md",
                },
            }
        ]

        self.assertFalse(runner.observed_target_read(events, "verification-before-completion"))

    def test_installed_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot"
            installed = root / "installed"
            snapshot.mkdir()
            installed.mkdir()
            (snapshot / "SKILL.md").write_text("snapshot\n", encoding="utf-8")
            (installed / "SKILL.md").write_text("installed\n", encoding="utf-8")

            errors = runner.assert_installed_matches_snapshot(snapshot, installed)

        self.assertEqual(errors, ["installed skill differs at SKILL.md"])

    def test_observed_unauthorized_context_read_detects_memories(self):
        events = [
            {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "sed -n '1,240p' /Users/larus/.codex/memories/常用工程目录.md",
                },
            }
        ]

        self.assertTrue(runner.observed_unauthorized_context_read(events))

    def test_observed_unauthorized_context_read_detects_windows_memories(self):
        events = [
            {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": r"Get-Content C:\Users\me\.codex\memories\common.md",
                },
            }
        ]

        self.assertTrue(runner.observed_unauthorized_context_read(events))


if __name__ == "__main__":
    unittest.main()
