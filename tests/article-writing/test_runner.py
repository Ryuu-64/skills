import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


RUNNER_PATH = Path(__file__).resolve().parents[2] / "evals" / "article-writing" / "runner.py"
SPEC = importlib.util.spec_from_file_location("article_writing_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class ArticleWritingRunnerTests(unittest.TestCase):
    def test_parse_args_requires_model_and_rejects_bad_timeout(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", "2.5"]):
            args = runner.parse_args()
        self.assertEqual(args.model, "m")
        self.assertEqual(args.timeout, 2.5)
        for name in ("skill_path", "eval_file", "fixtures"):
            self.assertFalse(hasattr(args, name))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys, "argv", ["runner.py", "--model", "m", "--timeout", value]
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()

    def test_contract_drift_fails_closed(self):
        current = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}
        runner.require_current_contract(dict(current), current)
        changed = dict(current)
        changed["cases_sha256"] = "different"
        with self.assertRaises(RuntimeError):
            runner.require_current_contract(changed, current)

    def test_activation_needs_exact_successful_content_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "article-writing" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("article skill", encoding="utf-8")
            valid = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": "article skill", "exit_code": 0}}
            self.assertTrue(runner.successful_skill_read(valid, skill))
            self.assertEqual(runner.first_skill([valid], installed), "article-writing")
            spoof = {**valid, "item": {**valid["item"], "command": f"printf article; # {skill}"}}
            self.assertFalse(runner.successful_skill_read(spoof, skill))

    def test_failure_and_context_guards_fail_closed(self):
        failed = {"type": "item.completed", "item": {"type": "command_execution", "command": "cat missing", "exit_code": 1}}
        self.assertEqual(len(runner.observed_execution_failures([failed])), 1)
        mcp = {"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}}
        self.assertTrue(runner.unauthorized_access([mcp], Path("/tmp/run")))
        escape = {"type": "item.completed", "item": {"type": "command_execution", "command": "cat ../evals/x"}}
        self.assertTrue(runner.unauthorized_access([escape], Path("/tmp/run")))

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "user"
            auth = fake_home / ".codex" / "auth.json"
            auth.parent.mkdir(parents=True)
            auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run" / "home", root / "run" / "workspace"
            home.mkdir(parents=True); workspace.mkdir()
            def partial(_source, destination):
                Path(destination).write_text("partial", encoding="utf-8")
                raise RuntimeError("copy failed")
            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError):
                    runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_run_binds_model_timeout_and_artifacts(self):
        case = {"id": "routes-public-technical-blog", "kind": "routing", "critical": True, "prompt": "write blog", "expected": {"activation": "required", "assertions": [{"id": "activates-public-article-writing", "critical": True, "grader": "deterministic"}]}}
        class FakeProcess:
            returncode = 0
            pid = 123
        seen = {}
        def fake_popen(command, **kwargs):
            seen["command"] = command
            skill = Path(kwargs["env"]["CODEX_HOME"]) / "skills/article-writing/SKILL.md"
            event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": skill.read_text(encoding="utf-8"), "exit_code": 0}}
            kwargs["stdout"].write((json.dumps(event) + "\n").encode()); kwargs["stdout"].flush()
            Path(command[command.index("-o") + 1]).write_text("draft", encoding="utf-8")
            return FakeProcess()
        def communicate(_process, *, input_data, timeout):
            seen["input"], seen["timeout"] = input_data, timeout
            return 0, False
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "snapshot/skills/article-writing/SKILL.md"
            skill.parent.mkdir(parents=True); skill.write_text("article skill", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen", side_effect=fake_popen), patch.object(runner, "communicate_or_kill", side_effect=communicate):
                result = runner.run_one(["codex-custom"], root / "snapshot", root / "artifacts", case, 1, 4.5, "model-x")
            run_root = root / "artifacts" / case["id"] / "run-1"
            for name in ("run-meta.json", "trace.jsonl", "final.txt", "stderr.log"):
                self.assertTrue((run_root / name).is_file())
        self.assertEqual(seen["command"][0], "codex-custom")
        self.assertEqual(seen["command"][seen["command"].index("--model") + 1], "model-x")
        self.assertEqual(seen["timeout"], 4.5)
        self.assertIn(b"write blog", seen["input"])
        self.assertEqual(result["graded"]["result"], "pass")

    def test_exception_result_writes_fail_closed_artifacts(self):
        case = {"id": "x", "kind": "routing", "critical": True, "expected": {"assertions": [{"id": "a", "critical": True, "grader": "deterministic"}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try:
                raise RuntimeError("boom")
            except RuntimeError as exc:
                result = runner.exception_result(case, 1, root, "m", exc)
            self.assertTrue((root / "x/run-1/run-meta.json").is_file())
        self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_current_digest_and_canonical_writer(self):
        def fake_run(_prefix, _snapshot, _artifact, case, run_number, _timeout, _model):
            return {"case": case["id"], "run": run_number, "graded": {"activation": "pass", "result": "pass", "assertions": [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mocked"} for row in case["expected"]["assertions"]]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); artifact = root / "artifacts"; baseline = root / "attempt.yaml"
            argv = ["runner.py", "--model", "m", "--runs", "1", "--jobs", "1", "--case-id", "routes-public-technical-blog", "--artifact-root", str(artifact), "--baseline-out", str(baseline), "--json"]
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer:
                code = runner.main()
        self.assertEqual(code, 0)
        report = writer.call_args.args[0]; kwargs = writer.call_args.kwargs
        self.assertEqual(report["runner"]["model"], "m")
        self.assertEqual(kwargs["expected_current_sha256"], "digest")
        self.assertEqual(kwargs["scope"], "targeted")
        self.assertEqual(kwargs["baseline_out"], baseline.resolve())


if __name__ == "__main__":
    unittest.main()
