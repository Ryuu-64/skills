from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml


ROOT = Path(__file__).resolve().parents[2]
ADAPTER_SOURCE = ROOT / "evals/plain-language/harbor/adapter/src"
REWARDKIT_SOURCE = ROOT / "skill-writing/harbor/rewardkit"
for source in (ADAPTER_SOURCE, REWARDKIT_SOURCE):
    if str(source) not in sys.path:
        sys.path.insert(0, str(source))

from plain_language_harbor_adapter.adapter import PlainLanguageAdapter
if "rewardkit" not in sys.modules:
    rewardkit_stub = types.ModuleType("rewardkit")

    def criterion(*_args, **_kwargs):
        def decorate(function):
            return function

        return decorate

    rewardkit_stub.criterion = criterion
    sys.modules["rewardkit"] = rewardkit_stub
from skill_eval_criteria import response_only_skill_route_outcome


CASES = ROOT / "evals/plain-language/cases.yaml"
ENTRY_SPEC = importlib.util.spec_from_file_location(
    "plain_language_harbor_entry",
    ROOT / "evals/plain-language/harbor/run_calibrated_harbor.py",
)
assert ENTRY_SPEC and ENTRY_SPEC.loader
harbor_entry = importlib.util.module_from_spec(ENTRY_SPEC)
ENTRY_SPEC.loader.exec_module(harbor_entry)


class PlainLanguageHarborAdapterTests(unittest.TestCase):
    def test_generates_one_independent_task_per_case(self):
        expected = len(yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"])
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generated, skipped, selected = PlainLanguageAdapter(CASES, output).run()
            self.assertEqual((generated, skipped, selected), (expected, 0, expected))
            self.assertEqual(len(list(output.iterdir())), expected)
            for task in output.iterdir():
                self.assertTrue((task / "task.toml").is_file())
                self.assertTrue((task / "instruction.md").is_file())
                self.assertTrue((task / "tests/activation/checks.py").is_file())
                self.assertNotIn(b"\r\n", (task / "tests/test.sh").read_bytes())

    def test_generation_is_deterministic(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            PlainLanguageAdapter(CASES, Path(first)).run()
            PlainLanguageAdapter(CASES, Path(second)).run()
            first_files = {
                path.relative_to(first): path.read_bytes()
                for path in Path(first).rglob("*")
                if path.is_file()
            }
            second_files = {
                path.relative_to(second): path.read_bytes()
                for path in Path(second).rglob("*")
                if path.is_file()
            }
            self.assertEqual(first_files, second_files)

    def test_normalized_route_outcome_preserves_composite_contract(self):
        self.assertTrue(
            response_only_skill_route_outcome(
                expected_route="plain-language",
                forbidden_route=None,
                selected_route="plain-language",
                read_contract_valid=True,
                protocol_matches=True,
                workspace_matches=True,
            )
        )
        self.assertFalse(
            response_only_skill_route_outcome(
                expected_route="plain-language",
                forbidden_route=None,
                selected_route="plain-language",
                read_contract_valid=False,
                protocol_matches=True,
                workspace_matches=True,
            )
        )

    def test_result_gate_rejects_trial_errors(self):
        with tempfile.TemporaryDirectory() as temporary:
            job_dir = Path(temporary)
            (job_dir / "result.json").write_text(
                '{"n_total_trials": 2, "stats": {'
                '"n_completed_trials": 2, "n_errored_trials": 1, '
                '"n_cancelled_trials": 0}}',
                encoding="utf-8",
            )
            self.assertFalse(harbor_entry.completed_without_trial_errors(job_dir))

    def test_calibration_failure_stops_before_generation_and_harbor(self):
        failed = Mock(returncode=1)
        with patch.object(sys, "argv", ["run_calibrated_harbor.py"]), patch.dict(
            "os.environ", {"DEEPSEEK_API_KEY": "test"}, clear=False
        ), patch.object(harbor_entry.subprocess, "run", return_value=failed) as run:
            result = harbor_entry.main()

        self.assertEqual(result, 1)
        self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
