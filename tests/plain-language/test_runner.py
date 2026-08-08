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
from model_grader_support import windows_powershell_mojibake_variants  # noqa: E402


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


def powershell_read_event(path: Path):
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": f'powershell.exe -Command "cat {path}"',
            "aggregated_output": powershell_mojibake(path.read_text(encoding="utf-8")),
            "exit_code": 0,
        },
    }


def powershell_single_quoted_read_event(path: Path):
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": f"powershell.exe -Command 'cat {path}'",
            "aggregated_output": powershell_mojibake(path.read_text(encoding="utf-8")),
            "exit_code": 0,
        },
    }


def powershell_mojibake(text: str) -> str:
    return next(iter(windows_powershell_mojibake_variants(text)))


class PlainLanguageRunnerTests(unittest.TestCase):
    def test_protocol_markers_allow_markdown_line_break_spaces(self):
        final = (
            "Evaluation mode: response-only-protocol  \n"
            "Observed execution: none\n\n"
            "Answer.\n"
        )

        self.assertTrue(runner.has_protocol_markers(final))

    def test_api_login_prefix_suppresses_chatgpt_auth_copy(self):
        self.assertTrue(
            runner.api_login_requested([
                "codex",
                "-c",
                'forced_login_method="api"',
            ])
        )
        self.assertFalse(
            runner.api_login_requested([
                "codex",
                "-c",
                'model_provider="deepseek"',
            ])
        )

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

    def test_evaluation_prompt_allows_no_skill_and_requires_a_standalone_read(self):
        prompt = runner.evaluation_prompt(Path("/isolated/home"), "Rewrite this.")

        self.assertIn("If no skill applies, do not read a skill.", prompt)
        self.assertIn("cat <absolute-path-to-SKILL.md>", prompt)
        self.assertIn("Do not combine that read with pwd", prompt)

    def test_deterministic_routing_is_bounded(self):
        context = {
            "entry": runner.SKILL_NAME,
            "final": "",
            "tool_attempts": [],
            "protocol_markers": True,
            "unchanged": True,
            "unauthorized": False,
            "skill_read_contract_ok": True,
        }
        self.assertEqual(
            runner.deterministic_grade("activates-explicit-plain-language", context)["outcome"],
            "pass",
        )
        context["entry"] = None
        self.assertEqual(
            runner.deterministic_grade("rejects-brief-only", context)["outcome"],
            "pass",
        )
        context["entry"] = "caveman"
        self.assertEqual(
            runner.deterministic_grade("defers-explicit-caveman-mode-to-caveman", context)["outcome"],
            "pass",
        )
        context["entry"] = "article-writing"
        self.assertEqual(
            runner.deterministic_grade("defers-public-longform-to-article-writing", context)["outcome"],
            "pass",
        )
        context["entry"] = "durable-docs-writing"
        self.assertEqual(
            runner.deterministic_grade("defers-internal-doc-writing-to-durable-docs", context)["outcome"],
            "pass",
        )
        context["entry"] = "docs-audit"
        self.assertEqual(
            runner.deterministic_grade("defers-repository-doc-audit-to-docs-audit", context)["outcome"],
            "pass",
        )
        context["entry"] = "research"
        self.assertEqual(
            runner.deterministic_grade("defers-research-request-to-research", context)["outcome"],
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
                    ["target-codex"], ["grader-codex"], root / "snapshot", root / "artifacts", case, 1,
                    2.0, "target", "grader", {"status": "pass"}
                )
        self.assertEqual(result["activation"], "pass")
        self.assertEqual(result["graded"]["result"], "pass")

    def test_run_one_uses_separate_grader_prefix_for_model_assertions(self):
        case = {
            "id": "model-graded",
            "kind": "behavior",
            "critical": True,
            "prompt": "讲大白话",
            "expected": {
                "activation": "required",
                "assertions": [{
                    "id": "explains",
                    "statement": "explain",
                    "grader": "model",
                    "critical": True,
                }],
            },
        }
        observed = {}

        def fake_run(prefix, home, _workspace, _prompt, run_root, _timeout, _model):
            observed["target_prefix"] = prefix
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
            return 0, False, final, trace, stderr, prefix + ["exec"]

        def fake_grade(prefix, _case, _final, run_root, _run_number, _timeout, _model):
            observed["grader_prefix"] = prefix
            path = run_root / "model-grader" / "model-grade.json"
            path.parent.mkdir(exist_ok=True)
            path.write_text("{}", encoding="utf-8")
            return {"explains": runner.evidence("pass", "ok")}, path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/plain-language")
            with patch.object(runner, "run_codex", side_effect=fake_run), patch.object(
                runner, "grade_model_assertions", side_effect=fake_grade
            ):
                result = runner.run_one(
                    ["target-codex"], ["grader-codex"], root / "snapshot", root / "artifacts", case, 1,
                    2.0, "target", "grader", {"status": "pass"}
                )

        self.assertEqual(observed["target_prefix"], ["target-codex"])
        self.assertEqual(observed["grader_prefix"], ["grader-codex"])
        self.assertEqual(result["graded"]["result"], "pass")

    def test_windows_powershell_skill_read_satisfies_trace_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "plain-language/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "header line with enough ascii before \u2192 reason and enough ascii after\n"
                "Treat \u201cI still don't understand\u201d as failed explanation with enough ascii tail\n"
                "footer line with stable ascii content for contract coverage\n",
                encoding="utf-8",
            )

            entry, contract_ok, attempts = runner.skill_read_trace(
                [powershell_read_event(skill)], installed, ("plain-language",)
            )

        self.assertEqual(entry, "plain-language")
        self.assertTrue(contract_ok)
        self.assertEqual(attempts, ["plain-language"])

    def test_single_quoted_windows_powershell_skill_read_satisfies_trace_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "plain-language/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "header line with enough ascii before \u2192 reason and enough ascii after\n"
                "Treat \u201cI still don't understand\u201d as failed explanation with enough ascii tail\n"
                "footer line with stable ascii content for contract coverage\n",
                encoding="utf-8",
            )

            entry, contract_ok, attempts = runner.skill_read_trace(
                [powershell_single_quoted_read_event(skill)], installed, ("plain-language",)
            )

        self.assertEqual(entry, "plain-language")
        self.assertTrue(contract_ok)
        self.assertEqual(attempts, ["plain-language"])

    def test_partial_skill_read_does_not_satisfy_trace_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "plain-language/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("line one\nline two\n", encoding="utf-8")
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"sed -n '1p' {skill}",
                    "aggregated_output": "line one\n",
                    "exit_code": 0,
                },
            }

            entry, contract_ok, attempts = runner.skill_read_trace(
                [event], installed, ("plain-language",)
            )

        self.assertIsNone(entry)
        self.assertFalse(contract_ok)
        self.assertEqual(attempts, ["plain-language"])

    def test_multiple_skill_reads_do_not_satisfy_trace_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            events = []
            for name in ("plain-language", "caveman"):
                skill = installed / name / "SKILL.md"
                skill.parent.mkdir(parents=True)
                skill.write_text(f"{name}\n", encoding="utf-8")
                events.append(read_event(skill))

            entry, contract_ok, attempts = runner.skill_read_trace(
                events, installed, ("plain-language", "caveman")
            )

        self.assertIsNone(entry)
        self.assertFalse(contract_ok)
        self.assertEqual(attempts, ["plain-language", "caveman"])

    def test_compound_skill_reads_do_not_satisfy_trace_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            paths = []
            for name in ("plain-language", "caveman"):
                skill = installed / name / "SKILL.md"
                skill.parent.mkdir(parents=True)
                skill.write_text(f"{name}\n", encoding="utf-8")
                paths.append(skill)
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f'/bin/zsh -lc "cat {paths[0]} && cat {paths[1]}"',
                    "aggregated_output": "plain-language\ncaveman\n",
                    "exit_code": 0,
                },
            }

            entry, contract_ok, attempts = runner.skill_read_trace(
                [event], installed, ("plain-language", "caveman")
            )

        self.assertIsNone(entry)
        self.assertFalse(contract_ok)
        self.assertEqual(attempts, ["plain-language", "caveman"])

    def test_cases_use_only_supported_graders(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        graders = {
            assertion["grader"]
            for case in suite["cases"]
            for assertion in case["expected"]["assertions"]
        }
        self.assertEqual(graders, {"deterministic", "model"})

    def test_epoch_schedule_runs_each_case_once_before_repeating(self):
        cases = [
            {"id": "a", "critical": True},
            {"id": "b", "critical": True},
            {"id": "c", "critical": False},
        ]

        def passing_worker(case, run_number):
            return {
                "case": case["id"],
                "run": run_number,
                "graded": {"result": "pass"},
            }

        schedule = runner.run_epoch_schedule(cases, 2, 2, 7, passing_worker)

        first_epoch = schedule["submission_order"][:3]
        second_epoch = schedule["submission_order"][3:]
        self.assertEqual({item.rsplit(":", 1)[0] for item in first_epoch}, {"a", "b", "c"})
        self.assertEqual({item.rsplit(":", 1)[0] for item in second_epoch}, {"a", "b", "c"})
        self.assertTrue(all(item.endswith("run-1") for item in first_epoch))
        self.assertTrue(all(item.endswith("run-2") for item in second_epoch))
        self.assertEqual(schedule["completed_epochs"], 2)
        self.assertFalse(schedule["stopped_after_critical"])

    def test_epoch_schedule_stops_repeats_after_critical_failure(self):
        cases = [
            {"id": "critical", "critical": True},
            {"id": "normal", "critical": False},
        ]

        def failing_worker(case, run_number):
            return {
                "case": case["id"],
                "run": run_number,
                "graded": {
                    "result": "fail" if case["id"] == "critical" else "pass"
                },
            }

        schedule = runner.run_epoch_schedule(cases, 3, 2, 1, failing_worker)

        self.assertEqual({row["run"] for row in schedule["results"]}, {1})
        self.assertEqual({row["case"] for row in schedule["results"]}, {"critical", "normal"})
        self.assertEqual(schedule["completed_epochs"], 1)
        self.assertTrue(schedule["stopped_after_critical"])


if __name__ == "__main__":
    unittest.main()
