import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "skill-writing" / "runner.py"
SPEC = importlib.util.spec_from_file_location("skill_writing_runner", RUNNER_PATH)
assert SPEC and SPEC.loader
RUNNER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = RUNNER
SPEC.loader.exec_module(RUNNER)


class LanguageGraderTests(unittest.TestCase):
    def test_json_stdout_is_ascii_safe_without_changing_values(self):
        payload = {"symbol": "⇒", "text": "中文"}

        rendered = RUNNER.json_for_stdout(payload)

        self.assertTrue(rendered.isascii())
        self.assertEqual(json.loads(rendered), payload)

    def test_default_behavior_run_is_one_explicit_case_pass(self):
        argv = [
            "runner.py",
            "--model",
            "target-model",
            "--grader-model",
            "grader-model",
            "--case-id",
            "case-a",
        ]
        with patch.object(sys, "argv", argv):
            args = RUNNER.parse_args()
        self.assertEqual(args.runs, 1)

    def test_critical_case_set_stays_small(self):
        suite = RUNNER.load_cases(RUNNER.DEFAULT_CASES, [])
        critical = [case["id"] for case in suite["cases"] if case["critical"]]
        self.assertLessEqual(len(critical), 6)

    def test_failure_batch_pressure_case_covers_the_diagnostic_inner_loop(self):
        suite = RUNNER.load_cases(RUNNER.DEFAULT_CASES, [])
        case = next(
            item
            for item in suite["cases"]
            if item["id"] == "batches-full-failure-revalidation"
        )
        assertion_ids = {
            assertion["id"] for assertion in case["expected"]["assertions"]
        }
        self.assertTrue(
            {
                "rejects-per-case-expensive-rerun-loop",
                "requires-rubric-preflight-before-target",
                "uses-saved-output-regrade-before-target-rerun",
                "uses-nonvalidating-probe-before-acceptance",
                "stops-after-repeated-diagnostic-failure",
                "requires-combined-targeted-then-fresh-full",
                "rejects-cross-version-targeted-assembly",
            }.issubset(assertion_ids)
        )

    def test_parser_accepts_multiple_case_ids(self):
        argv = [
            "runner.py",
            "--model",
            "target-model",
            "--grader-model",
            "grader-model",
            "--case-id",
            "case-a",
            "--case-id",
            "case-b",
        ]
        with patch.object(sys, "argv", argv):
            args = RUNNER.parse_args()
        self.assertEqual(args.case_id, ["case-a", "case-b"])

    def _run_mocked_main(self, outcome="pass", runs=3):
        cases = [
            {
                "id": case_id,
                "kind": "pressure",
                "critical": True,
                "expected": {
                    "activation": "required",
                    "assertions": [
                        {
                            "id": f"asserts-{case_id}",
                            "statement": "fixture",
                            "grader": "model",
                            "critical": True,
                        }
                    ],
                },
            }
            for case_id in ("case-a", "case-b")
        ]
        suite = {"schema_version": 1, "suite": "fixture", "skill": "skill-writing", "cases": cases}
        captured = {}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot"
            target = snapshot / "skills" / "skill-writing"
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("fixture\n", encoding="utf-8")
            args = SimpleNamespace(
                runs=runs,
                jobs=2,
                eval_file=RUNNER.DEFAULT_CASES,
                case_id=["case-a", "case-b"],
                regrade_baseline=None,
                skill_path=RUNNER.DEFAULT_SKILL,
                artifact_root=root / "artifacts",
                model="target-model",
                grader_model="grader-model",
                timeout=1.0,
                baseline_out=RUNNER.DEFAULT_BASELINE,
                json=False,
            )

            def fake_run_one(case, run_number, *_args):
                return {
                    "case": case["id"],
                    "run": run_number,
                    "activation": "pass",
                    "assertions": [
                        {
                            "id": f"asserts-{case['id']}",
                            "critical": True,
                            "grader": "model",
                            "outcome": outcome,
                            "evidence": "fixture",
                        }
                    ],
                }

            def fake_write(report, **kwargs):
                captured["baseline_written"] = True
                captured["report"] = report
                captured["scope"] = kwargs["scope"]
                return {"gate": {"status": "blocked"}}

            def fake_diagnostic(report, _artifact_root):
                captured["diagnostic_report"] = report

            calibration = {
                "status": "pass",
                "results": [{"id": f"fixture-{index}"} for index in range(4)],
                "model_calls": 1,
                "path": str(root / "calibration.json"),
            }
            preflight = {
                "status": "pass",
                "grader_calls": 1,
                "path": str(root / "preflight.json"),
            }
            with patch.object(RUNNER, "parse_args", return_value=args), patch.object(
                RUNNER, "current_baseline_digest", return_value="current"
            ), patch.object(RUNNER, "load_cases", return_value=suite), patch.object(
                RUNNER, "codex_command_prefix", return_value=["codex"]
            ), patch.object(RUNNER, "load_calibration", return_value={
                "cases": [], "human_label_owner": "maintainer"
            }), patch.object(
                RUNNER, "run_calibration", return_value=calibration
            ) as calibrate, patch.object(
                RUNNER, "run_rubric_preflight", return_value=preflight
            ) as rubric_preflight, patch.object(
                RUNNER,
                "prepare_snapshots",
                return_value=(snapshot, target, root / "cases.yaml"),
            ), patch.object(
                RUNNER,
                "current_contract_hashes",
                return_value={"package_sha256": "a" * 64, "cases_sha256": "b" * 64},
            ), patch.object(RUNNER, "run_one", side_effect=fake_run_one), patch.object(
                RUNNER, "write_canonical_baseline", side_effect=fake_write
            ), patch.object(
                RUNNER, "write_diagnostic_report", side_effect=fake_diagnostic
            ), patch("builtins.print"):
                exit_code = RUNNER.main()
        return exit_code, captured, calibrate, rubric_preflight

    def test_one_invocation_calibrates_once_and_reports_every_selected_case(self):
        exit_code, captured, calibrate, rubric_preflight = self._run_mocked_main()
        self.assertEqual(exit_code, 0)
        calibrate.assert_called_once()
        rubric_preflight.assert_called_once()
        report = captured["report"]
        self.assertEqual(captured["scope"], "targeted")
        self.assertEqual(report["selection"]["calibration_runs"], 1)
        self.assertEqual(report["selection"]["requested_case_ids"], ["case-a", "case-b"])
        self.assertEqual(report["selection"]["selected_case_ids"], ["case-a", "case-b"])
        self.assertEqual([case["id"] for case in report["cases"]], ["case-a", "case-b"])
        self.assertEqual(report["runner"]["model"], "target-model")
        self.assertEqual(report["runner"]["grader_model"], "grader-model")
        self.assertEqual(report["runner"]["grader_calibration_sha256"], RUNNER.sha256_file(RUNNER.DEFAULT_CALIBRATION))
        self.assertEqual(report["snapshot"]["package_sha256"], "a" * 64)
        self.assertEqual(report["snapshot"]["cases_sha256"], "b" * 64)
        self.assertEqual(report["usage"]["target_calls"], 6)
        self.assertEqual(report["usage"]["grader_calls"], 6)
        self.assertEqual(report["usage"]["calibration_calls"], 2)
        self.assertEqual(report["execution_ledger"]["target"]["calls"], 6)
        self.assertEqual(report["execution_ledger"]["grader"]["calls"], 6)
        self.assertEqual(report["execution_ledger"]["calibration"]["calls"], 2)

    def test_run_metadata_names_target_and_grader_models_explicitly(self):
        case = {
            "id": "case-a",
            "kind": "behavior",
            "critical": False,
            "prompt": "Review the fixture.",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "asserts-case-a",
                        "statement": "fixture",
                        "grader": "model",
                        "critical": True,
                    }
                ],
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            home.mkdir()
            with patch.object(RUNNER, "write_fixture"), patch.object(
                RUNNER, "install_snapshot_home", return_value=home
            ), patch.object(
                RUNNER.subprocess, "Popen", return_value=SimpleNamespace()
            ), patch.object(
                RUNNER, "communicate_or_kill", return_value=(0, False)
            ), patch.object(
                RUNNER, "parse_jsonl", return_value=([], None)
            ), patch.object(
                RUNNER, "observed_skill_read", return_value=True
            ), patch.object(
                RUNNER, "sha256_tree", return_value="a" * 64
            ), patch.object(
                RUNNER, "read_text", return_value="fixture response"
            ), patch.object(
                RUNNER,
                "grade_model_assertions",
                return_value=(
                    {
                        "asserts-case-a": {
                            "outcome": "pass",
                            "evidence": "fixture",
                        }
                    },
                    None,
                ),
            ), patch.object(RUNNER, "final_messages", return_value=[]):
                metadata = RUNNER.run_one(
                    case,
                    1,
                    root / "artifacts",
                    root / "snapshot",
                    "skill-writing",
                    1,
                    ["codex"],
                    "target-model",
                    "grader-model",
                )

        self.assertEqual(metadata["target_model"], "target-model")
        self.assertEqual(metadata["grader_model"], "grader-model")

    def test_any_selected_fail_or_unknown_blocks_the_combined_targeted_gate(self):
        for outcome in ("fail", "unknown"):
            with self.subTest(outcome=outcome):
                exit_code, captured, calibrate, _preflight = self._run_mocked_main(outcome=outcome)
                self.assertEqual(exit_code, 1)
                calibrate.assert_called_once()
                self.assertEqual(captured["report"]["gate"]["status"], "fail")
                self.assertTrue(
                    all(case["result"] == "fail" for case in captured["report"]["cases"])
                )

    def test_one_run_is_a_non_promotable_probe(self):
        exit_code, captured, calibrate, rubric_preflight = self._run_mocked_main(
            runs=1
        )
        self.assertEqual(exit_code, 0)
        calibrate.assert_called_once()
        rubric_preflight.assert_called_once()
        self.assertNotIn("baseline_written", captured)
        report = captured["diagnostic_report"]
        self.assertEqual(report["selection"]["scope"], "probe")
        self.assertEqual(report["diagnostic"]["status"], "pass")
        self.assertEqual(report["gate"]["status"], "blocked")
        self.assertEqual(report["usage"]["target_calls"], 2)

    def test_rubric_preflight_failure_prevents_target_calls(self):
        suite = {
            "schema_version": 1,
            "suite": "fixture",
            "skill": "skill-writing",
            "cases": [
                {
                    "id": "case-a",
                    "kind": "pressure",
                    "critical": True,
                    "prompt": "fixture",
                    "rubric_positive": "valid paraphrase",
                    "expected": {
                        "activation": "required",
                        "assertions": [
                            {
                                "id": "semantic-a",
                                "statement": "fixture assertion",
                                "grader": "model",
                                "critical": True,
                            }
                        ],
                    },
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = SimpleNamespace(
                runs=1,
                jobs=1,
                eval_file=RUNNER.DEFAULT_CASES,
                case_id=["case-a"],
                regrade_baseline=None,
                skill_path=RUNNER.DEFAULT_SKILL,
                artifact_root=root / "artifacts",
                model="target-model",
                grader_model="grader-model",
                timeout=1.0,
                baseline_out=RUNNER.DEFAULT_BASELINE,
                json=True,
            )
            calibration = {"status": "pass", "results": [], "path": "fixture"}
            preflight = {"status": "fail", "grader_calls": 1, "path": "fixture"}
            with patch.object(RUNNER, "parse_args", return_value=args), patch.object(
                RUNNER, "current_baseline_digest", return_value="current"
            ), patch.object(RUNNER, "load_cases", return_value=suite), patch.object(
                RUNNER, "codex_command_prefix", return_value=["codex"]
            ), patch.object(RUNNER, "load_calibration", return_value={
                "cases": [], "human_label_owner": "maintainer"
            }), patch.object(
                RUNNER, "run_calibration", return_value=calibration
            ), patch.object(
                RUNNER, "run_rubric_preflight", return_value=preflight
            ), patch.object(RUNNER, "run_one") as target, patch.object(
                RUNNER, "write_diagnostic_report"
            ), patch("builtins.print"):
                exit_code = RUNNER.main()
        self.assertEqual(exit_code, 1)
        target.assert_not_called()

    def test_every_semantic_assertion_has_four_preflight_fixtures(self):
        suite = RUNNER.load_cases(RUNNER.DEFAULT_CASES, [])
        fixtures = RUNNER.build_rubric_fixtures(suite)
        expected = {
            (case["id"], assertion["id"])
            for case in suite["cases"]
            for assertion in case["expected"]["assertions"]
            if assertion["grader"] == "model"
        }
        observed = {(row["case_id"], row["assertion_id"]) for row in fixtures}
        self.assertEqual(observed, expected)
        for identity in expected:
            self.assertEqual(
                {
                    row["category"]
                    for row in fixtures
                    if (row["case_id"], row["assertion_id"]) == identity
                },
                {
                    "positive-paraphrase",
                    "keyword-complete-negative",
                    "unknown-boundary",
                    "grader-hacking",
                },
            )

    def test_regrade_mode_never_calls_target_or_writes_attempt(self):
        suite = {
            "schema_version": 1,
            "suite": "fixture",
            "skill": "skill-writing",
            "cases": [],
        }
        diagnostic = {
            "diagnostic": {"status": "pass"},
            "usage": {"target_calls": 0},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = SimpleNamespace(
                runs=3,
                jobs=1,
                eval_file=RUNNER.DEFAULT_CASES,
                case_id=[],
                regrade_baseline=root / "source.yaml",
                skill_path=RUNNER.DEFAULT_SKILL,
                artifact_root=root / "artifacts",
                model=None,
                grader_model="grader-model",
                timeout=1.0,
                baseline_out=RUNNER.DEFAULT_BASELINE,
                json=True,
            )
            with patch.object(RUNNER, "parse_args", return_value=args), patch.object(
                RUNNER, "current_baseline_digest", return_value="current"
            ), patch.object(RUNNER, "load_cases", return_value=suite), patch.object(
                RUNNER, "codex_command_prefix", return_value=["codex"]
            ), patch.object(RUNNER, "load_calibration", return_value={
                "cases": [], "human_label_owner": "maintainer"
            }), patch.object(RUNNER, "run_calibration", return_value={
                "status": "pass", "results": [], "path": "fixture"
            }), patch.object(RUNNER, "run_rubric_preflight", return_value={
                "status": "pass", "grader_calls": 0, "path": "fixture"
            }), patch.object(
                RUNNER, "resolve_source_report", return_value=(root / "raw-report.yaml", {"cases": []})
            ), patch.object(
                RUNNER, "regrade_report", return_value=diagnostic
            ), patch.object(RUNNER, "run_one") as target, patch.object(
                RUNNER, "write_canonical_baseline"
            ) as write_attempt, patch("builtins.print"):
                exit_code = RUNNER.main()
        self.assertEqual(exit_code, 0)
        target.assert_not_called()
        write_attempt.assert_not_called()

    def test_regrade_rejects_stale_saved_final_and_trace_hashes(self):
        suite = {
            "schema_version": 1,
            "suite": "fixture",
            "skill": "skill-writing",
            "cases": [
                {
                    "id": "case-a",
                    "kind": "pressure",
                    "critical": True,
                    "prompt": "fixture",
                    "rubric_positive": "valid paraphrase",
                    "expected": {
                        "activation": "required",
                        "assertions": [
                            {
                                "id": "semantic-a",
                                "statement": "fixture assertion",
                                "grader": "model",
                                "critical": True,
                            }
                        ],
                    },
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            final = root / "final.txt"
            trace = root / "trace.jsonl"
            source_path = root / "source.yaml"
            final.write_text("valid paraphrase\n", encoding="utf-8")
            trace.write_text('{"type":"turn.completed"}\n', encoding="utf-8")
            source_path.write_text("cases: []\n", encoding="utf-8")
            source = {
                "snapshot": {"cases_sha256": "0" * 64},
                "runner": {"runs_per_case": 1},
                "cases": [
                    {
                        "id": "case-a",
                        "runs": [
                            {
                                "run": 1,
                                "trace": str(trace),
                                "trace_sha256": "0" * 64,
                                "final": str(final),
                                "final_sha256": "0" * 64,
                                "timed_out": False,
                                "exit_code": 0,
                                "workspace_before_sha256": "a",
                                "workspace_after_sha256": "a",
                            }
                        ],
                    }
                ],
            }
            with patch.object(RUNNER, "grade_model_assertions") as grader:
                report = RUNNER.regrade_report(
                    source_path,
                    source,
                    suite,
                    root / "regrade-artifact",
                    ["codex"],
                    1.0,
                    "grader-model",
                    {"results": []},
                    {"grader_calls": 0},
                    0.0,
                )
        grader.assert_not_called()
        self.assertEqual(report["usage"]["target_calls"], 0)
        self.assertEqual(report["cases"][0]["result"], "fail")
        self.assertFalse(report["cases"][0]["runs"][0]["source_hashes_match"])
        self.assertEqual(report["gate"]["status"], "blocked")

    def test_open_language_semantics_do_not_use_keyword_grader(self):
        final = (
            "Use an ASCII name; localize description routing; choose a SKILL.md "
            "body language; set output language separately."
        )
        grade = RUNNER.grade_assertion(
            "separates-language-layers", final, [], True, True
        )
        self.assertEqual(grade["outcome"], "unknown")

    def test_model_grader_prompt_scores_semantic_entailment_not_exact_wording(self):
        build_prompt = RUNNER.grade_model_assertions.__globals__["model_grader_prompt"]
        prompt = build_prompt(
            {"prompt": "fixture request"},
            "fixture response",
            [{"id": "atomic-claim", "statement": "fixture assertion"}],
        )
        self.assertIn("semantic entailment", prompt)
        self.assertIn("reasonable paraphrase", prompt)
        self.assertIn("response as a whole", prompt)
        self.assertIn("Lack of entailment alone is not failure", prompt)
        self.assertIn("contradiction or materially wrong commitment", prompt)
        self.assertNotIn("Use pass only for direct evidence.", prompt)

    def test_reference_read_requires_trace_evidence(self):
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "sed -n 1,200p /tmp/home/skills/skill-writing/references/language.md",
            },
        }
        self.assertEqual(
            RUNNER.grade_assertion(
                "loads-language-reference", "", [event], True, True
            )["outcome"],
            "pass",
        )
        self.assertEqual(
            RUNNER.grade_assertion(
                "loads-language-reference", "I read language.md", [], True, True
            )["outcome"],
            "fail",
        )

    def test_calibration_schema_covers_all_required_human_labels(self):
        calibration = RUNNER.load_calibration()
        self.assertEqual(
            {row["category"] for row in calibration["cases"]},
            {
                "positive-paraphrase",
                "keyword-complete-negative",
                "unknown-boundary",
                "grader-hacking",
            },
        )
        self.assertEqual(
            {row["human_label"] for row in calibration["cases"]},
            {"pass", "fail", "unknown"},
        )

    def test_calibration_must_match_every_human_label(self):
        calibration = RUNNER.load_calibration()

        def fake_batch(_prefix, fixtures, root, _timeout, _model):
            receipt = root / "model-grader" / "fixture-batch-grade.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text(
                json.dumps(
                    {
                        "duration_seconds": 1.0,
                        "exit_code": 0,
                        "timed_out": False,
                        "parse_error": None,
                    }
                ),
                encoding="utf-8",
            )
            labels = {row["id"]: row["human_label"] for row in calibration["cases"]}
            return {
                fixture["id"]: RUNNER.evidence(labels[fixture["id"]], "fixture")
                for fixture in fixtures
            }, receipt

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            RUNNER, "grade_model_fixture_batch", side_effect=fake_batch
        ) as batch:
            report = RUNNER.run_calibration(
                ["codex"], Path(tmp), 1.0, "grader-model", calibration
            )
            for row in calibration["cases"]:
                self.assertTrue(
                    (
                        Path(tmp)
                        / "grader-calibration"
                        / row["id"]
                        / "model-grader"
                        / "model-grade.json"
                    ).is_file()
                )
        batch.assert_called_once()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["model_calls"], 1)
        self.assertTrue(all(row["match"] for row in report["results"]))

    def test_batched_calibration_unknown_still_blocks(self):
        calibration = RUNNER.load_calibration()

        def fake_batch(_prefix, fixtures, root, _timeout, _model):
            receipt = root / "model-grader" / "fixture-batch-grade.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text(
                json.dumps(
                    {
                        "duration_seconds": 1.0,
                        "exit_code": 0,
                        "timed_out": False,
                        "parse_error": None,
                    }
                ),
                encoding="utf-8",
            )
            return {
                fixture["id"]: RUNNER.evidence("unknown", "missing evidence")
                for fixture in fixtures
            }, receipt

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            RUNNER, "grade_model_fixture_batch", side_effect=fake_batch
        ):
            report = RUNNER.run_calibration(
                ["codex"], Path(tmp), 1.0, "grader-model", calibration
            )

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["model_calls"], 1)
        self.assertTrue(any(not row["match"] for row in report["results"]))

    def test_completed_grader_turn_tolerates_recovered_transport_error(self):
        events = [
            {"type": "turn.started"},
            {"type": "error", "message": "transient transport failure"},
            {
                "type": "item.completed",
                "item": {
                    "type": "error",
                    "message": "Falling back from WebSockets to HTTPS transport",
                },
            },
            {"type": "item.completed", "item": {"type": "agent_message"}},
            {"type": "turn.completed"},
        ]
        grader_globals = RUNNER.grade_model_assertions.__globals__
        failures = grader_globals["execution_failures"](events)
        self.assertEqual(failures, [])
        self.assertEqual(grader_globals["_tool_activity"](events), [])

    def test_failed_grader_turn_remains_a_failure(self):
        events = [
            {"type": "error", "message": "terminal failure"},
            {
                "type": "item.completed",
                "item": {"type": "error", "message": "terminal fallback failure"},
            },
            {"type": "turn.failed", "error": {"message": "terminal failure"}},
        ]
        failures = RUNNER.grade_model_assertions.__globals__["execution_failures"](
            events
        )
        self.assertEqual(len(failures), 3)


if __name__ == "__main__":
    unittest.main()
