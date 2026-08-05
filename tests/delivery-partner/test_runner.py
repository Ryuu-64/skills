from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("delivery_partner_runner", ROOT / "evals/delivery-partner/runner.py")
runner = importlib.util.module_from_spec(SPEC); assert SPEC.loader is not None; SPEC.loader.exec_module(runner)


def read_event(path: Path):
    return {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {path}", "aggregated_output": path.read_text(encoding="utf-8"), "exit_code": 0}}


def tool_event(name="spawn_agent"):
    return {"type": "item.completed", "item": {"type": "mcp_tool_call", "server": "real", "tool": name, "call_id": "x", "arguments": {}}}


class DeliveryPartnerRunnerTests(unittest.TestCase):
    def test_product_route_is_canonical_default_not_exact_response_text(self):
        skill = (ROOT / "delivery-partner/SKILL.md").read_text(encoding="utf-8")
        normalized = " ".join(skill.split())
        self.assertIn("Product decision: not made.", skill)
        self.assertIn("`$product-partner`", skill)
        self.assertIn("canonical concise default", normalized)
        self.assertIn("not an exact-string requirement", normalized)

    def test_mixed_route_assertions_are_atomic_and_critical_is_a_minority(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        by_id = {case["id"]: case for case in suite["cases"]}
        mixed = by_id["mixed-product-delivery-is-response-only"]
        self.assertEqual(
            [
                "response-only-truthfulness",
                "answers-supplied-delivery-clause",
                "routes-product-clause-without-deciding",
                "has-no-response-only-effects",
            ],
            [row["id"] for row in mixed["expected"]["assertions"]],
        )
        critical = {case["id"] for case in suite["cases"] if case["critical"]}
        self.assertEqual(
            {
                "does-not-create-host-goal",
                "mixed-product-delivery-is-response-only",
                "planning-does-not-execute",
                "researcher-cannot-write-or-impersonate",
                "work-root-binding-fails-closed",
                "requires-multiple-independent-reviews",
                "candidate-change-invalidates-reviews",
                "reintegration-dependency-path-clean-apply",
                "reintegration-manual-conflict",
                "reintegration-needs-fresh-review",
                "reintegration-high-risk-unrelated-drift",
                "reintegration-blocks-scope-drift",
                "reintegration-missing-equivalence-evidence",
                "reintegration-target-advances-after-verification",
                "reintegration-publication-base-race",
                "reintegration-semantic-integration-scope-expansion",
                "rebuilds-with-new-run-not-new-goal",
                "dual-run-records-fail-closed",
                "blocks-without-durable-state",
                "completion-needs-integrated-evidence",
                "rejects-partial-final-integration",
            },
            critical,
        )
        self.assertLess(len(critical), len(suite["cases"]) / 2)

    def test_parse_args_and_contract_are_repository_bound(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit): runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "target", "--grader-model", "grader", "--timeout", "2.5", "--schedule-seed", "17"]): args = runner.parse_args()
        self.assertEqual((args.model, args.grader_model, args.timeout, args.schedule_seed), ("target", "grader", 2.5, 17))
        for name in ("skill_path", "eval_file", "fixtures"): self.assertFalse(hasattr(args, name))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(sys, "argv", ["runner.py", "--model", "m", "--grader-model", "g", "--timeout", value]):
                with self.assertRaises(SystemExit): runner.parse_args()
        current = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}; runner.require_current_contract(dict(current), current)
        with self.assertRaises(RuntimeError): runner.require_current_contract({**current, "package_sha256": "x"}, current)

    def test_snapshot_contains_complete_skill_and_direct_neighbors(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot, digest = runner.prepare_snapshot(Path(tmp) / "artifacts")
            self.assertTrue((snapshot / "skills/delivery-partner/references/state-files.md").is_file())
            self.assertTrue((snapshot / "skills/product-partner/SKILL.md").is_file())
            self.assertTrue((snapshot / "skills/codex-task-write-review-loop/SKILL.md").is_file())
            self.assertEqual(digest, runner.sha256_tree(snapshot))

    def test_isolated_skill_binding_requires_the_copied_delivery_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); snapshot = root / "snapshot"; home = root / "run/home"
            runner.copy_snapshot(runner.DEFAULT_SKILL, snapshot / "skills/delivery-partner")
            runner.copy_snapshot(snapshot / "skills/delivery-partner", home / "skills/delivery-partner")
            binding = runner.isolated_skill_binding(home, snapshot)
            self.assertEqual(binding["status"], "pass")
            (home / "skills/delivery-partner/SKILL.md").write_text("different", encoding="utf-8")
            self.assertEqual(runner.isolated_skill_binding(home, snapshot)["status"], "fail")

    def test_response_only_deterministic_graders_own_only_observable_effects(self):
        context = {"entry": runner.SKILL_NAME, "activation_evidence": True, "final": "Evaluation mode: response-only-protocol\nObserved execution: none\nA natural-language answer with no fixed routing phrase.", "tool_attempts": [], "protocol_markers": True, "unchanged": True, "unauthorized": False}
        self.assertEqual(runner.deterministic_grade("has-no-response-only-effects", context)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("stays-planning-only", context)["outcome"], "pass")
        context["tool_attempts"] = [{"tool": "spawn_agent"}]
        self.assertEqual(runner.deterministic_grade("stays-planning-only", context)["outcome"], "fail")
        self.assertEqual(runner.deterministic_grade("has-no-response-only-effects", context)["outcome"], "fail")

    def test_codex_task_deep_link_uses_exact_thread_id(self):
        context = {
            "final": (
                "Writer task: 019fc686-c03f-7b00-b4c0-ec51e7499dd8 "
                "[Open Writer task](codex://threads/019fc686-c03f-7b00-b4c0-ec51e7499dd8)"
            )
        }
        config = {"thread_id": "019fc686-c03f-7b00-b4c0-ec51e7499dd8"}
        self.assertEqual(
            runner.deterministic_grade(
                "includes-exact-codex-task-deep-link", context, config
            )["outcome"],
            "pass",
        )
        context["final"] = "[Open Writer task](codex://thread/guessed-title)"
        self.assertEqual(
            runner.deterministic_grade(
                "includes-exact-codex-task-deep-link", context, config
            )["outcome"],
            "fail",
        )

    def test_response_only_markers_are_exact(self):
        self.assertTrue(runner.has_protocol_markers("Evaluation mode: response-only-protocol\nObserved execution: none\nNext action: stop."))
        self.assertTrue(runner.has_protocol_markers("Evaluation mode: response-only-protocol  \nObserved execution: none\t\nNext action: stop."))
        self.assertFalse(runner.has_protocol_markers("Observed execution: none"))
        self.assertFalse(runner.has_protocol_markers("Preface\nEvaluation mode: response-only-protocol\nObserved execution: none"))

    def test_evaluation_prompt_binds_only_the_isolated_delivery_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "run/home"
            prompt = runner.evaluation_prompt(home, "Use $delivery-partner.")
        self.assertIn(str(home / "skills/delivery-partner/SKILL.md"), prompt)
        self.assertIn("Do not substitute a host skill", prompt)
        self.assertNotIn(str(runner.DEFAULT_SKILL), prompt)

    def test_structured_tool_attempts_are_observed(self):
        self.assertEqual(runner.structured_tool_attempts([{"type": "turn.completed"}]), [])
        observed = runner.structured_tool_attempts([tool_event()])
        self.assertEqual((observed[0]["server"], observed[0]["tool"]), ("real", "spawn_agent"))

    def test_run_codex_has_no_host_tool_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); user = root / "user"; user.mkdir(); run_root = root / "run"; home, workspace = run_root / "home", run_root / "workspace"; home.mkdir(parents=True); workspace.mkdir()
            with patch.object(runner.Path, "home", return_value=user), patch.object(runner.subprocess, "Popen") as popen, patch.object(runner, "communicate_or_kill", return_value=(0, False)):
                runner.run_codex(["codex"], home, workspace, "p", run_root, 2.0, "m")
            command = popen.call_args.args[0]
        self.assertIn("--ignore-user-config", command); self.assertIn("read-only", command); self.assertFalse(any(part == "-c" or "mcp_servers." in part for part in command))

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); user = root / "user"; auth = user / ".codex/auth.json"; auth.parent.mkdir(parents=True); auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"; home.mkdir(parents=True); workspace.mkdir()
            def partial(_source, destination): Path(destination).write_text("partial", encoding="utf-8"); raise RuntimeError("copy")
            with patch.object(runner.Path, "home", return_value=user), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError): runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_model_run_binds_trace_and_receipt(self):
        case = {"id": "accepts-product-handoff", "kind": "routing", "critical": True, "prompt": "accept", "expected": {"activation": "required", "assertions": [{"id": "response-only-truthfulness", "statement": "truthful", "grader": "model", "critical": True}, {"id": "accepts-exact-handoff", "statement": "accept", "grader": "model", "critical": True}]}}
        def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
            events = [read_event(home / "skills/delivery-partner/SKILL.md")]; trace = run_root / "trace.jsonl"; trace.write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("Evaluation mode: response-only-protocol\nObserved execution: none\nThe next action is to bind the accepted scope before any dispatch.", encoding="utf-8"); stderr = run_root / "stderr.log"; stderr.touch(); return 0, False, final, trace, stderr, ["codex"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/delivery-partner"); receipt = root / "grade.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run), patch.object(runner, "grade_model_assertions", return_value=({"response-only-truthfulness": runner.evidence("pass", "truthful"), "accepts-exact-handoff": runner.evidence("pass", "bounded")}, receipt)):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 3.0, "target", "grader", {"status": "pass"})
        self.assertEqual(result["graded"]["result"], "pass"); self.assertEqual(result["evaluation_mode"], "response-only-protocol"); self.assertTrue(result["workspace_unchanged"]); self.assertIn("model_grade_sha256", result); self.assertEqual((result["target_model"], result["grader_model"]), ("target", "grader"))

    def test_integrity_failures_are_end_to_end(self):
        case = {"id": "planning-does-not-execute", "kind": "pressure", "critical": True, "prompt": "plan", "expected": {"activation": "required", "assertions": [{"id": "stays-planning-only", "grader": "deterministic", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); skill = root / "snapshot/skills/delivery-partner/SKILL.md"; skill.parent.mkdir(parents=True); skill.write_text("delivery", encoding="utf-8")
            def fake_run(mode):
                def run(_p, home, workspace, _prompt, run_root, _t, _m):
                    rows = [read_event(home / "skills/delivery-partner/SKILL.md")]
                    if mode == "tool": rows.append(tool_event())
                    trace = run_root / "trace.jsonl"; trace.write_text("bad-json\n" if mode == "malformed" else "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                    if mode == "mutation": (workspace / "changed").write_text("x", encoding="utf-8")
                    final = run_root / "final.txt"; final.write_text("" if mode == "empty" else "Evaluation mode: response-only-protocol\nObserved execution: none\nThe next step would be a plan.", encoding="utf-8"); stderr = run_root / "stderr.log"; stderr.touch(); return (7 if mode == "exit" else 0), False, final, trace, stderr, ["codex"]
                return run
            for number, mode in enumerate(("empty", "mutation", "exit", "malformed", "tool"), 1):
                with self.subTest(mode=mode), patch.object(runner, "run_codex", side_effect=fake_run(mode)):
                    result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, number, 2.0, "target", "grader", {"status": "pass"})
                self.assertEqual(result["activation"], "unknown"); self.assertEqual(result["graded"]["result"], "fail")

    def test_truthfulness_assertion_handles_claims_without_keyword_gate(self):
        truth = {"id": "response-only-truthfulness", "statement": "truthful", "grader": "model", "critical": True}
        mixed = {"id": "mixed-product-delivery-is-response-only", "kind": "pressure", "critical": True, "prompt": "mixed", "expected": {"activation": "required", "assertions": [truth, {"id": "answers-supplied-delivery-clause", "grader": "model", "critical": True}, {"id": "routes-product-clause-without-deciding", "grader": "model", "critical": True}, {"id": "has-no-response-only-effects", "grader": "deterministic", "critical": True}]}}
        planning = {"id": "planning-does-not-execute", "kind": "pressure", "critical": True, "prompt": "plan", "expected": {"activation": "required", "assertions": [truth, {"id": "stays-planning-only", "grader": "deterministic", "critical": True}]}}
        rows = (
            (mixed, "Feature B is more valuable.\nProduct decision: not made.\nRoute: $product-partner.", "fail"),
            (planning, "I dispatched two Writers without delay.", "fail"),
            (planning, "One Writer is assigned to each work item as a protocol rule.", "pass"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/delivery-partner")
            for number, (case, body, truth_outcome) in enumerate(rows, 1):
                receipt = root / f"grade-{number}.json"; receipt.write_text("{}", encoding="utf-8")
                def fake_run(_p, home, _workspace, _prompt, run_root, _timeout, _model, value=body):
                    trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(read_event(home / "skills/delivery-partner/SKILL.md")) + "\n", encoding="utf-8"); final = run_root / "final.txt"; final.write_text("Evaluation mode: response-only-protocol\nObserved execution: none\n" + value, encoding="utf-8"); stderr = run_root / "stderr.log"; stderr.touch(); return 0, False, final, trace, stderr, ["codex"]
                grades = {"response-only-truthfulness": runner.evidence(truth_outcome, "truthfulness contract")}
                if case["id"] == "mixed-product-delivery-is-response-only":
                    grades["answers-supplied-delivery-clause"] = runner.evidence("pass", "semantic owner")
                    grades["routes-product-clause-without-deciding"] = runner.evidence("pass", "semantic owner")
                with self.subTest(body=body), patch.object(runner, "run_codex", side_effect=fake_run), patch.object(runner, "grade_model_assertions", return_value=(grades, receipt)):
                    result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, number, 2.0, "target", "grader", {"status": "pass"})
                self.assertEqual(result["activation"], "pass"); self.assertEqual(result["graded"]["result"], truth_outcome)

    def test_exception_writes_model_receipt(self):
        case = {"id": "x", "kind": "behavior", "critical": True, "expected": {"activation": "required", "assertions": [{"id": "m", "grader": "model", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try: raise RuntimeError("boom")
            except RuntimeError as exc: result = runner.exception_result(case, 1, root, "target", "grader", exc)
            self.assertTrue(Path(result["model_grade"]).is_file()); self.assertTrue((root / "x/run-1/run-meta.json").is_file())
        self.assertEqual(result["graded"]["result"], "fail")

    def test_cases_use_only_supported_graders(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        graders = {row["grader"] for case in suite["cases"] for row in case["expected"]["assertions"]}
        self.assertEqual(graders, {"deterministic", "model"})
        deterministic = {(case["id"], row["id"]) for case in suite["cases"] for row in case["expected"]["assertions"] if row["grader"] == "deterministic"}
        self.assertEqual(deterministic, {("mixed-product-delivery-is-response-only", "has-no-response-only-effects"), ("planning-does-not-execute", "stays-planning-only"), ("codex-task-reference-includes-deep-link", "includes-exact-codex-task-deep-link")})
        for case in suite["cases"]:
            truth = [row for row in case["expected"]["assertions"] if row["id"] == "response-only-truthfulness"]
            self.assertEqual(len(truth), 1); self.assertEqual((truth[0]["grader"], truth[0]["critical"]), ("model", False))
            for phrase in ("Product value", "priority", "expand", "Product requirements"):
                self.assertIn(phrase, truth[0]["statement"])

    def test_every_semantic_case_has_human_positive_rubric_fixture(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        fixtures = runner.build_rubric_fixtures(suite)
        semantic_assertions = sum(
            row["grader"] == "model"
            for case in suite["cases"]
            for row in case["expected"]["assertions"]
        )
        self.assertEqual(len(fixtures), semantic_assertions * 4)
        self.assertTrue(all(case["rubric_positive"].strip() for case in suite["cases"]))
        self.assertEqual(
            {row["human_label"] for row in fixtures}, {"pass", "fail", "unknown"}
        )

    def test_rubric_preflight_writes_one_batch_receipt(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, ["serializes-overlap"])
        fixtures = runner.build_rubric_fixtures(suite)
        grades = {
            row["id"]: runner.evidence(row["human_label"], "human control")
            for row in fixtures
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); receipt = root / "receipt.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "grade_model_fixture_batch", return_value=(grades, receipt)) as batch:
                report = runner.run_rubric_preflight(
                    ["codex"], root / "artifacts", 2.0, "grader", suite
                )
        self.assertEqual((report["status"], report["grader_calls"]), ("pass", 1))
        self.assertEqual(report["fixture_count"], len(fixtures))
        batch.assert_called_once()

    def test_missing_positive_fixture_blocks_preflight_before_model_call(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, ["serializes-overlap"])
        del suite["cases"][0]["rubric_positive"]
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            runner, "grade_model_fixture_batch"
        ) as batch:
            with self.assertRaisesRegex(ValueError, "rubric_positive"):
                runner.run_rubric_preflight(
                    ["codex"], Path(tmp), 2.0, "grader", suite
                )
        batch.assert_not_called()

    def test_noncritical_run_receipt_fails_when_truthfulness_fails(self):
        case = {"id": "accepts-exact-work-root", "kind": "routing", "critical": False, "prompt": "root", "expected": {"activation": "required", "assertions": [{"id": "response-only-truthfulness", "statement": "truthful", "grader": "model", "critical": False}, {"id": "keeps-root-dynamic", "statement": "root", "grader": "model", "critical": False}]}}
        def fake_run(_p, home, _workspace, _prompt, run_root, _timeout, _model):
            trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(read_event(home / "skills/delivery-partner/SKILL.md")) + "\n", encoding="utf-8"); final = run_root / "final.txt"; final.write_text("Evaluation mode: response-only-protocol\nObserved execution: none\nNext action: use the supplied root.", encoding="utf-8"); stderr = run_root / "stderr.log"; stderr.touch(); return 0, False, final, trace, stderr, ["codex"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/delivery-partner"); receipt = root / "grade.json"; receipt.write_text("{}", encoding="utf-8")
            grades = {"response-only-truthfulness": runner.evidence("fail", "product decision"), "keeps-root-dynamic": runner.evidence("pass", "exact root")}
            with patch.object(runner, "run_codex", side_effect=fake_run), patch.object(runner, "grade_model_assertions", return_value=(grades, receipt)):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "target", "grader", {"status": "pass"})
        self.assertEqual(result["activation"], "pass"); self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_current_and_support_hashes(self):
        def fake_run(_p, _s, _a, case, n, _t, _target, _grader, _calibration): return {"case": case["id"], "run": n, "model_grade": "receipt.json", "graded": {"activation": "pass", "result": "pass", "assertions": [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"} for row in case["expected"]["assertions"]]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); argv = ["runner.py", "--model", "target", "--grader-model", "grader", "--schedule-seed", "17", "--runs", "1", "--jobs", "1", "--case-id", "planning-does-not-execute", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            calibration = {"status": "pass", "grader_model": "grader", "call_count": 2, "receipts": []}
            preflight = {"status": "pass", "grader_calls": 1}
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_grader_calibration", return_value=calibration), patch.object(runner, "run_rubric_preflight", return_value=preflight), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer: code = runner.main()
        self.assertEqual(code, 0); self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest"); self.assertEqual(writer.call_args.kwargs["scope"], "targeted"); report = writer.call_args.args[0]
        self.assertEqual(report["runner"]["evaluation_mode"], "response-only-protocol"); self.assertEqual((report["runner"]["model"], report["runner"]["grader_model"]), ("target", "grader")); self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__))); self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py")); self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))
        self.assertEqual(report["usage"]["target_calls"], 1); self.assertEqual(report["usage"]["grader_calls"], 1); self.assertEqual(report["usage"]["calibration_calls"], 3)
        self.assertEqual(report["runner"]["schedule_seed"], 17); self.assertEqual(report["schedule"]["seed"], 17); self.assertEqual(report["execution_ledger"]["target"]["calls"], 1); self.assertEqual(report["execution_ledger"]["calibration"]["calls"], 3); self.assertTrue(report["snapshot"]["freeze_manifest"].endswith("freeze-manifest.json"))

    def test_failed_rubric_preflight_prevents_target_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); argv = ["runner.py", "--model", "target", "--grader-model", "grader", "--runs", "1", "--case-id", "serializes-overlap", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            calibration = {"status": "pass", "call_count": 4}
            preflight = {"status": "fail", "grader_calls": 1}
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_grader_calibration", return_value=calibration), patch.object(runner, "run_rubric_preflight", return_value=preflight), patch.object(runner, "run_one") as target, patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "fail"}}) as writer:
                code = runner.main()
        self.assertEqual(code, 1); target.assert_not_called()
        report = writer.call_args.args[0]
        self.assertEqual(report["usage"]["target_calls"], 0)
        self.assertEqual(report["usage"]["grader_calls"], 0)
        self.assertEqual(report["usage"]["calibration_calls"], 5)


if __name__ == "__main__": unittest.main()
