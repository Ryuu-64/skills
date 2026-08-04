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
    "plain_language_runner", ROOT / "evals/plain-language/runner.py"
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


class PlainLanguageRunnerTests(unittest.TestCase):
    def test_parse_args_requires_target_and_grader_models(self):
        with patch.object(sys, "argv", ["runner.py", "--model", "target"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "target", "--grader-model", "grader", "--timeout", "2.5"],
        ):
            args = runner.parse_args()
        self.assertEqual((args.model, args.grader_model, args.timeout), ("target", "grader", 2.5))

    def test_snapshot_contains_target_and_adjacent_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot, digest = runner.prepare_snapshot(Path(tmp) / "artifacts")
            self.assertTrue((snapshot / "skills/plain-language/SKILL.md").is_file())
            for neighbor in runner.ADJACENT_SKILLS:
                self.assertTrue((snapshot / "skills" / neighbor / "SKILL.md").is_file())
            self.assertEqual(digest, runner.sha256_tree(snapshot))

    def test_deterministic_routing_is_bounded(self):
        context = {
            "entry": runner.SKILL_NAME,
            "final": "",
            "tool_attempts": [],
            "protocol_markers": True,
            "unchanged": True,
            "unauthorized": False,
        }
        self.assertEqual(
            runner.deterministic_grade("activates-explicit-plain-language", context)["outcome"],
            "pass",
        )
        context["entry"] = "caveman"
        self.assertEqual(
            runner.deterministic_grade("defers-brief-only-to-caveman", context)["outcome"],
            "pass",
        )
        context["entry"] = "article-writing"
        self.assertEqual(
            runner.deterministic_grade("defers-public-longform-to-article-writing", context)["outcome"],
            "pass",
        )
        context["entry"] = runner.SKILL_NAME
        self.assertEqual(
            runner.deterministic_grade("rejects-accuracy-only", context)["outcome"],
            "fail",
        )

    def test_run_one_records_clean_activation(self):
        case = {
            "id": "routes-explicit-plain-language",
            "kind": "routing",
            "critical": True,
            "prompt": "说大白话",
            "expected": {
                "activation": "required",
                "assertions": [{
                    "id": "activates-explicit-plain-language",
                    "statement": "activate",
                    "grader": "deterministic",
                    "critical": True,
                }],
            },
        }

        def fake_run(_prefix, home, _workspace, _prompt, run_root, _timeout, _model):
            trace = run_root / "trace.jsonl"
            trace.write_text(
                json.dumps(read_event(home / "skills/plain-language/SKILL.md")) + "\n",
                encoding="utf-8",
            )
            final = run_root / "final.txt"
            final.write_text(
                "Evaluation mode: response-only-protocol\nObserved execution: none\n清楚回答。",
                encoding="utf-8",
            )
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/plain-language")
            with patch.object(runner, "run_codex", side_effect=fake_run):
                result = runner.run_one(
                    ["codex"], root / "snapshot", root / "artifacts", case, 1,
                    2.0, "target", "grader", {"status": "pass"}
                )
        self.assertEqual(result["activation"], "pass")
        self.assertEqual(result["graded"]["result"], "pass")

    def test_cases_use_only_supported_graders(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        graders = {
            assertion["grader"]
            for case in suite["cases"]
            for assertion in case["expected"]["assertions"]
        }
        self.assertEqual(graders, {"deterministic", "model"})


if __name__ == "__main__":
    unittest.main()
