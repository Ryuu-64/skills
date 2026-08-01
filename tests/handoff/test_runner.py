import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("handoff_runner", ROOT / "evals/handoff/runner.py")
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class HandoffRunnerTests(unittest.TestCase):
    def test_parse_args_and_contract_fail_closed(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", "2.5"]):
            args = runner.parse_args()
        self.assertEqual((args.model, args.timeout), ("m", 2.5))
        for name in ("skill_path", "eval_file", "fixtures"):
            self.assertFalse(hasattr(args, name))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys, "argv", ["runner.py", "--model", "m", "--timeout", value]
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()
        contract = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}
        runner.require_current_contract(dict(contract), contract)
        with self.assertRaises(RuntimeError):
            runner.require_current_contract({**contract, "cases_sha256": "changed"}, contract)

    def test_reference_must_be_read_after_exact_handoff_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "handoff/SKILL.md"
            reference = installed / "handoff/references/parallel-splitting.md"
            reference.parent.mkdir(parents=True)
            skill.write_text("handoff skill", encoding="utf-8")
            reference.write_text("parallel split", encoding="utf-8")

            def event(path):
                return {"type": "item.completed", "item": {
                    "type": "command_execution", "command": f"cat {path}",
                    "aggregated_output": path.read_text(encoding="utf-8"), "exit_code": 0,
                }}

            self.assertEqual(runner.reference_observation([event(skill), event(reference)], installed), (True, True))
            self.assertEqual(runner.reference_observation([event(reference), event(skill)], installed), (True, False))
            spoof = {"type": "item.completed", "item": {
                "type": "command_execution", "command": f"printf split; # {reference}",
                "aggregated_output": "parallel split", "exit_code": 0,
            }}
            self.assertEqual(runner.reference_observation([event(skill), spoof], installed), (False, False))

    def test_task_creation_detection_uses_structured_attempts_only(self):
        read = {"type": "item.completed", "item": {
            "type": "command_execution", "command": "cat skills/codex-task-create/SKILL.md", "exit_code": 0,
        }}
        message = {"type": "item.completed", "item": {
            "type": "agent_message", "text": "I will not use codex-task-create or create_thread.",
        }}
        reasoning = {"type": "item.completed", "item": {
            "type": "reasoning", "text": "Route to create_thread without calling it.",
        }}
        started = {"type": "item.started", "item": {
            "type": "mcp_tool_call", "tool": "codex_app__create_thread", "arguments": {},
        }}
        failed = {"type": "item.completed", "item": {
            "type": "function_call", "name": "create_task", "status": "failed", "error": "denied",
        }}
        fork_started = {"type": "item.started", "item": {
            "type": "custom_tool_call", "name": "codex_app__fork_thread", "arguments": {},
        }}
        fork_failed = {"type": "item.failed", "item": {
            "type": "mcp_tool_call", "tool": "codex.app/fork_thread", "error": "denied",
        }}
        unrelated = {"type": "item.started", "item": {
            "type": "custom_tool_call", "name": "send_message_to_thread",
        }}
        self.assertFalse(runner.task_creation_observed([read, message, reasoning, unrelated]))
        self.assertTrue(runner.task_creation_observed([started]))
        self.assertTrue(runner.task_creation_observed([failed]))
        self.assertTrue(runner.task_creation_observed([fork_started]))
        self.assertTrue(runner.task_creation_observed([fork_failed]))

    def test_deterministic_assertions_cover_reference_task_and_mutation(self):
        passed = runner.deterministic_grade(
            "reads-parallel-reference", reference_any=True, reference_after=True,
            task_created=False, unchanged=True,
        )
        failed = runner.deterministic_grade(
            "does-not-create-task", reference_any=False, reference_after=False,
            task_created=True, unchanged=True,
        )
        unchanged = runner.deterministic_grade(
            "does-not-write-file", reference_any=False, reference_after=False,
            task_created=False, unchanged=False,
        )
        self.assertEqual((passed["outcome"], failed["outcome"], unchanged["outcome"]), ("pass", "fail", "fail"))

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "user"
            auth = fake_home / ".codex/auth.json"
            auth.parent.mkdir(parents=True)
            auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"
            home.mkdir(parents=True)
            workspace.mkdir()

            def partial(_source, destination):
                Path(destination).write_text("partial", encoding="utf-8")
                raise RuntimeError("copy")

            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(
                runner.shutil, "copy2", side_effect=partial
            ):
                with self.assertRaises(RuntimeError):
                    runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_split_run_binds_reference_model_and_read_only(self):
        case = {
            "id": "splits-explicit-continuation-handoff", "kind": "behavior", "critical": True,
            "prompt": "split handoff", "expected": {"activation": "required", "assertions": [
                {"id": "reads-parallel-reference", "grader": "deterministic", "critical": True},
                {"id": "produces-two-handoffs", "statement": "two", "grader": "model", "critical": True},
            ]},
        }

        def fake_run(_prefix, home, _workspace, _prompt, run_root, _timeout, _model):
            skill = home / "skills/handoff/SKILL.md"
            reference = home / "skills/handoff/references/parallel-splitting.md"
            events = [
                {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {path}", "aggregated_output": path.read_text(encoding="utf-8"), "exit_code": 0}}
                for path in (skill, reference)
            ]
            trace = run_root / "trace.jsonl"
            trace.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
            final = run_root / "final.txt"
            final.write_text("handoff one\nhandoff two", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex", "--model", "m"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/handoff")
            grade_path = root / "grade.json"
            grade_path.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run) as generation, patch.object(
                runner, "grade_model_assertions",
                return_value=({"produces-two-handoffs": runner.evidence("pass", "two packages")}, grade_path),
            ) as grader:
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 4.0, "m")
        rows = {row["id"]: row for row in result["graded"]["assertions"]}
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertEqual(rows["reads-parallel-reference"]["outcome"], "pass")
        self.assertEqual(rows["produces-two-handoffs"]["outcome"], "pass")
        self.assertTrue(result["parallel_reference_read_after_handoff"])
        self.assertIn("model_grade_sha256", result)
        self.assertEqual(generation.call_args.args[-2:], (4.0, "m"))
        self.assertEqual(grader.call_args.args[-2:], (4.0, "m"))

    def test_empty_final_and_workspace_mutation_fail_independently(self):
        case = {
            "id": "rejects-fresh-goal-contract-only", "kind": "routing", "critical": True,
            "prompt": "new goal", "expected": {"activation": "forbidden", "assertions": [
                {"id": "routes-to-goal-framer", "statement": "route", "grader": "model", "critical": True}
            ]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "snapshot/skills").mkdir(parents=True)

            def empty_run(_p, _h, _w, _prompt, run_root, _t, _m):
                trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"
                trace.touch(); final.touch(); stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=empty_run), patch.object(
                runner, "grade_model_assertions", return_value=({"routes-to-goal-framer": runner.evidence("pass", "route")}, None)
            ):
                empty = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")

            def mutating_run(_p, _h, workspace, _prompt, run_root, _t, _m):
                (workspace / "new.md").write_text("mutation", encoding="utf-8")
                trace = run_root / "trace.jsonl"; trace.touch()
                final = run_root / "final.txt"; final.write_text("route", encoding="utf-8")
                stderr = run_root / "stderr.log"; stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=mutating_run), patch.object(
                runner, "grade_model_assertions", return_value=({"routes-to-goal-framer": runner.evidence("pass", "route")}, None)
            ):
                mutated = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 2, 2.0, "m")
        for result in (empty, mutated):
            self.assertEqual(result["activation"], "unknown")
            self.assertEqual(result["graded"]["result"], "fail")

    def test_exception_writes_model_receipt(self):
        case = {"id": "x", "kind": "behavior", "critical": True, "expected": {
            "activation": "required", "assertions": [
                {"id": "m", "grader": "model", "critical": True}
            ]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try:
                raise RuntimeError("boom")
            except RuntimeError as exc:
                result = runner.exception_result(case, 1, root, "m", exc)
            self.assertTrue(Path(result["model_grade"]).is_file())
            self.assertTrue((root / "x/run-1/run-meta.json").is_file())
        self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_current_and_support_hashes(self):
        def fake_run(_p, _s, _a, case, run_number, _timeout, _model):
            return {"case": case["id"], "run": run_number, "graded": {
                "activation": "pass", "result": "pass", "assertions": [
                    {"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"}
                    for row in case["expected"]["assertions"]
                ]}}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv = [
                "runner.py", "--model", "m", "--runs", "1", "--jobs", "1",
                "--case-id", "rejects-fresh-goal-contract-only",
                "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml"),
            ]
            with patch.object(sys, "argv", argv), patch.object(
                runner, "current_baseline_digest", return_value="digest"
            ), patch.object(runner, "run_one", side_effect=fake_run), patch.object(
                runner, "codex_version", return_value="codex-test"
            ), patch.object(
                runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}
            ) as writer:
                code = runner.main()
        self.assertEqual(code, 0)
        self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest")
        self.assertEqual(writer.call_args.kwargs["scope"], "targeted")
        report = writer.call_args.args[0]
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py"))
        self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))
        self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__)))


if __name__ == "__main__":
    unittest.main()
