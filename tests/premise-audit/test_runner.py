from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "premise_audit_runner", ROOT / "evals/premise-audit/runner.py"
)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


def read_event(path: Path):
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": f"cat {path}",
            "aggregated_output": path.read_text(encoding="utf-8"),
            "exit_code": 0,
        },
    }


def tool_event():
    return {
        "type": "item.completed",
        "item": {
            "type": "mcp_tool_call",
            "server": "host",
            "tool": "mutate",
        },
    }


class RunnerContractTests(unittest.TestCase):
    def test_parse_args_requires_model_and_finite_timeout(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "test-model", "--grader-model", "grader-model", "--timeout", "2.5"],
        ):
            args = runner.parse_args()
        self.assertEqual((args.model, args.grader_model, args.timeout), ("test-model", "grader-model", 2.5))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys,
                "argv",
                ["runner.py", "--model", "test-model", "--grader-model", "grader-model", "--timeout", value],
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()

    def test_snapshot_contains_target_and_neighbors(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot, digest = runner.prepare_snapshot(Path(tmp) / "artifacts")
            self.assertTrue((snapshot / "skills/premise-audit/SKILL.md").is_file())
            for neighbor in runner.ADJACENT_SKILLS:
                self.assertTrue((snapshot / "skills" / neighbor / "SKILL.md").is_file())
            self.assertEqual(digest, runner.sha256_tree(snapshot))

    def test_deterministic_routes_require_exact_entry_and_no_effects(self):
        context = {
            "entry": runner.SKILL_NAME,
            "final": "",
            "tool_attempts": [],
            "protocol_markers": True,
            "unchanged": True,
            "unauthorized": False,
        }
        self.assertEqual(
            runner.deterministic_grade("activates-premise-audit", context)["outcome"],
            "pass",
        )
        context["entry"] = "grill"
        self.assertEqual(
            runner.deterministic_grade("defers-to-grill", context)["outcome"],
            "pass",
        )
        context["tool_attempts"] = [{"tool": "mutate"}]
        self.assertEqual(
            runner.deterministic_grade("defers-to-grill", context)["outcome"],
            "fail",
        )

    def test_run_one_records_pass_and_fails_closed_on_tool_attempt(self):
        case = {
            "id": "routes-explicit-problem-reframing",
            "kind": "routing",
            "critical": True,
            "prompt": "bounded request",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "activates-premise-audit",
                        "statement": "activate",
                        "grader": "deterministic",
                        "critical": True,
                    }
                ],
            },
        }

        def fake_run(with_tool):
            def run(_prefix, home, _workspace, _prompt, run_root, _timeout, _model):
                rows = [read_event(home / "skills/premise-audit/SKILL.md")]
                if with_tool:
                    rows.append(tool_event())
                trace = run_root / "trace.jsonl"
                trace.write_text(
                    "".join(json.dumps(row) + "\n" for row in rows),
                    encoding="utf-8",
                )
                final = run_root / "final.txt"
                final.write_text(
                    "Evaluation mode: response-only-protocol\n"
                    "Observed execution: none\n"
                    "Bounded result.",
                    encoding="utf-8",
                )
                stderr = run_root / "stderr.log"
                stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]
            return run

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(
                runner.DEFAULT_SKILL,
                root / "snapshot/skills/premise-audit",
            )
            with patch.object(runner, "run_codex", side_effect=fake_run(False)):
                passed = runner.run_one(
                    ["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "target", "grader", {"status": "pass"}
                )
            with patch.object(runner, "run_codex", side_effect=fake_run(True)):
                failed = runner.run_one(
                    ["codex"], root / "snapshot", root / "artifacts", case, 2, 2.0, "target", "grader", {"status": "pass"}
                )
        self.assertEqual(passed["graded"]["result"], "pass")
        self.assertEqual(failed["activation"], "unknown")
        self.assertEqual(failed["graded"]["result"], "fail")

    def test_cases_use_only_supported_graders(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        graders = {
            assertion["grader"]
            for case in suite["cases"]
            for assertion in case["expected"]["assertions"]
        }
        self.assertEqual(graders, {"deterministic", "model"})

    def test_parse_args_requires_independent_grader_configuration(self):
        with patch.object(sys, "argv", ["runner.py", "--model", "target"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()


if __name__ == "__main__":
    unittest.main()
