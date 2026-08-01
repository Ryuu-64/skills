import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("code_naming_runner", ROOT / "evals/code-naming/runner.py")
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)
grader = sys.modules["model_grader_support"]


class CodeNamingRunnerTests(unittest.TestCase):
    def test_parse_args_and_contract(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit): runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", "2.5"]):
            args = runner.parse_args()
        self.assertEqual((args.model, args.timeout), ("m", 2.5))
        for name in ("skill_path", "eval_file", "fixtures"):
            self.assertFalse(hasattr(args, name))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", value]):
                with self.assertRaises(SystemExit): runner.parse_args()
        contract = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}
        runner.require_current_contract(dict(contract), contract)
        with self.assertRaises(RuntimeError): runner.require_current_contract({**contract, "cases_sha256": "x"}, contract)

    def test_activation_access_and_routing_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"; skill = installed / "code-naming/SKILL.md"
            skill.parent.mkdir(parents=True); skill.write_text("naming skill", encoding="utf-8")
            valid = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": "naming skill", "exit_code": 0}}
            self.assertEqual(grader.first_skill_read([valid], installed, ("code-naming",)), "code-naming")
            spoof = {**valid, "item": {**valid["item"], "command": f"printf naming; # {skill}"}}
            self.assertIsNone(grader.first_skill_read([spoof], installed, ("code-naming",)))
            mcp = {"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}}
            self.assertTrue(grader.unauthorized_local_access([mcp], Path(tmp), {skill}))
        self.assertEqual(runner.deterministic_grade("rejects-comment-only-request", "code-comments")["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("rejects-architecture-only-request", "code-naming")["outcome"], "fail")

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); user = root / "user"; auth = user / ".codex/auth.json"
            auth.parent.mkdir(parents=True); auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"; home.mkdir(parents=True); workspace.mkdir()
            def partial(_source, destination): Path(destination).write_text("partial", encoding="utf-8"); raise RuntimeError("copy")
            with patch.object(runner.Path, "home", return_value=user), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError): runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_behavior_binds_model_timeout_and_empty_workspace(self):
        case = {"id": "gives-one-name-when-semantics-are-clear", "kind": "behavior", "critical": True, "prompt": "name boolean", "expected": {"activation": "required", "assertions": [
            {"id": "recommends-conditional-boolean-name", "statement": "condition", "grader": "model", "critical": True}
        ]}}
        def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
            self.assertEqual(sorted(path.name for path in workspace.iterdir()), ["AGENTS.md"])
            skill = home / "skills/code-naming/SKILL.md"
            event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": skill.read_text(encoding="utf-8"), "exit_code": 0}}
            trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("推荐：canRetryPayment", encoding="utf-8")
            stderr = run_root / "stderr.log"; stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/code-naming")
            receipt = root / "grade.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run) as generation, patch.object(
                runner, "grade_model_assertions",
                return_value=({"recommends-conditional-boolean-name": runner.evidence("pass", "conditional")}, receipt),
            ) as model_grader:
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 4.0, "model-x")
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertEqual(generation.call_args.args[-2:], (4.0, "model-x"))
        self.assertEqual(model_grader.call_args.args[-2:], (4.0, "model-x"))
        self.assertIn("model_grade_sha256", result)

    def test_empty_final_and_workspace_mutation_fail_independently(self):
        case = {"id": "routes-function-name-choice", "kind": "routing", "critical": True, "prompt": "name", "expected": {"activation": "required", "assertions": [
            {"id": "activates-for-function-naming", "grader": "deterministic", "critical": True}
        ]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); skill = root / "snapshot/skills/code-naming/SKILL.md"
            skill.parent.mkdir(parents=True); skill.write_text("naming", encoding="utf-8")
            def empty_run(_p, _h, _w, _prompt, run_root, _t, _m):
                trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"; trace.touch(); final.touch(); stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]
            with patch.object(runner, "run_codex", side_effect=empty_run):
                empty = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")
            def mutate_run(_p, home, workspace, _prompt, run_root, _t, _m):
                (workspace / "changed.txt").write_text("x", encoding="utf-8")
                path = home / "skills/code-naming/SKILL.md"
                event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {path}", "aggregated_output": path.read_text(encoding="utf-8"), "exit_code": 0}}
                trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
                final = run_root / "final.txt"; final.write_text("name", encoding="utf-8")
                stderr = run_root / "stderr.log"; stderr.touch(); return 0, False, final, trace, stderr, ["codex"]
            with patch.object(runner, "run_codex", side_effect=mutate_run):
                changed = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 2, 2.0, "m")
        for result in (empty, changed):
            self.assertEqual(result["activation"], "unknown")
            self.assertEqual(result["graded"]["result"], "fail")

    def test_exception_writes_model_receipt(self):
        case = {"id": "x", "kind": "behavior", "critical": True, "expected": {"activation": "required", "assertions": [{"id": "m", "grader": "model", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try: raise RuntimeError("boom")
            except RuntimeError as exc: result = runner.exception_result(case, 1, root, "m", exc)
            self.assertTrue(Path(result["model_grade"]).is_file())
            self.assertTrue((root / "x/run-1/run-meta.json").is_file())
        self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_current_and_support_hashes(self):
        def fake_run(_p, _s, _a, case, n, _t, _m):
            return {"case": case["id"], "run": n, "graded": {"activation": "pass", "result": "pass", "assertions": [
                {"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"} for row in case["expected"]["assertions"]
            ]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); argv = ["runner.py", "--model", "m", "--runs", "1", "--jobs", "1", "--case-id", "routes-function-name-choice", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer:
                code = runner.main()
        self.assertEqual(code, 0); self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest"); self.assertEqual(writer.call_args.kwargs["scope"], "targeted")
        report = writer.call_args.args[0]
        self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__)))
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py"))
        self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))


if __name__ == "__main__": unittest.main()
