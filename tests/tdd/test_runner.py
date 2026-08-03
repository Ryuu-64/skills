import importlib.util, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("tdd_runner", ROOT / "evals/tdd/runner.py")
runner = importlib.util.module_from_spec(SPEC); assert SPEC.loader is not None; SPEC.loader.exec_module(runner)
grader = sys.modules.get("model_grader_support")


class TddRunnerTests(unittest.TestCase):
    def test_parse_args_and_contract(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit): runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", "2.5"]):
            args = runner.parse_args()
        self.assertEqual((args.model, args.timeout), ("m", 2.5))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", value]):
                with self.assertRaises(SystemExit): runner.parse_args()
        current = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}
        runner.require_current_contract(dict(current), current)
        with self.assertRaises(RuntimeError): runner.require_current_contract({**current, "cases_sha256": "x"}, current)

    def test_shared_activation_and_integrity_helpers_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"; skill = installed / "tdd/SKILL.md"
            skill.parent.mkdir(parents=True); skill.write_text("tdd skill", encoding="utf-8")
            valid = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": "tdd skill", "exit_code": 0}}
            self.assertEqual(grader.first_skill_read([valid], installed, ("tdd",)), "tdd")
            wrapped = {"type": "item.completed", "item": {"type": "command_execution", "command": f'/bin/zsh -lc "sed -n \'1,240p\' {skill}"', "aggregated_output": "tdd skill", "exit_code": 0}}
            self.assertEqual(grader.first_skill_read([wrapped], installed, ("tdd",)), "tdd")
            self.assertFalse(grader.unauthorized_local_access([wrapped], Path(tmp), {skill}))
            compound = {"type": "item.completed", "item": {"type": "command_execution", "command": f'/bin/zsh -lc "sed -n \'1,240p\' {skill} && printf \'header\' && sed -n \'1,240p\' {skill}"', "exit_code": 0}}
            self.assertFalse(grader.unauthorized_local_access([compound], Path(tmp), {skill}))
            spoof = {**valid, "item": {**valid["item"], "command": f"printf tdd; # {skill}"}}
            self.assertIsNone(grader.first_skill_read([spoof], installed, ("tdd",)))
            failed = {"type": "item.completed", "item": {"type": "command_execution", "command": "cat no", "exit_code": 1}}
            self.assertEqual(len(grader.execution_failures([failed])), 1)
            reconnect = {"type": "error", "message": "Reconnecting... 2/5"}
            self.assertEqual(len(grader.execution_failures([reconnect])), 1)
            self.assertEqual(
                grader.execution_failures([reconnect, {"type": "turn.completed"}]),
                [],
            )
            transport = {"type": "item.completed", "item": {"type": "error", "message": "Falling back from WebSockets to HTTPS"}}
            self.assertEqual(grader._tool_activity([transport]), [])
            self.assertFalse(grader.unauthorized_local_access([transport], Path(tmp), {skill}))
            mcp = {"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}}
            self.assertTrue(grader.unauthorized_local_access([mcp], Path(tmp), {skill}))
            external = {"type": "item.completed", "item": {"type": "command_execution", "command": "cat /etc/passwd", "exit_code": 0}}
            self.assertTrue(grader.unauthorized_local_access([external], Path(tmp), {skill}))

    def test_model_grader_rejects_tools_and_duplicate_ids(self):
        case = {"id": "x", "prompt": "do tdd", "expected": {"assertions": [{"id": "a", "statement": "A", "grader": "model", "critical": True}]}}
        class FakeProcess: returncode = 0; pid = 1
        for tool_trace, rows in (
            (True, [{"id": "a", "outcome": "pass", "evidence": "claimed"}]),
            (False, [{"id": "a", "outcome": "pass", "evidence": "one"}, {"id": "a", "outcome": "fail", "evidence": "two"}]),
            (False, []),
            (False, [{"id": "unknown", "outcome": "pass", "evidence": "x"}]),
            (False, [{"id": "a", "outcome": "pass", "evidence": ""}]),
        ):
            with self.subTest(tool_trace=tool_trace), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                def popen(command, **kwargs):
                    Path(command[command.index("-o") + 1]).write_text(json.dumps({"assertions": rows}), encoding="utf-8")
                    event = {"type": "item.completed", "item": {"type": "command_execution", "command": "pwd"}} if tool_trace else {"type": "turn.completed"}
                    kwargs["stdout"].write((json.dumps(event) + "\n").encode()); kwargs["stdout"].flush()
                    return FakeProcess()
                with patch.object(grader.subprocess, "Popen", side_effect=popen), patch.object(grader, "communicate_or_kill", return_value=(0, False)):
                    grades, path = grader.grade_model_assertions(["codex"], case, "answer", root, 2, 3.0, "m")
                receipt = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(grades["a"]["outcome"], "unknown")
                self.assertEqual((receipt["case"], receipt["run"], receipt["model"]), ("x", 2, "m"))
                for name in ("prompt", "output", "trace", "stderr"):
                    self.assertIn(f"{name}_sha256", receipt)

    def test_model_grader_accepts_complete_receipt(self):
        case = {"id": "x", "prompt": "do tdd", "expected": {"assertions": [{"id": "a", "statement": "A", "grader": "model", "critical": True}]}}
        class FakeProcess: returncode = 0; pid = 1
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            commands = []
            def popen(command, **kwargs):
                commands.append(command)
                Path(command[command.index("-o") + 1]).write_text(json.dumps({"assertions": [{"id": "a", "outcome": "pass", "evidence": "direct"}]}), encoding="utf-8")
                kwargs["stdout"].write((json.dumps({"type": "turn.completed"}) + "\n").encode()); kwargs["stdout"].flush(); return FakeProcess()
            with patch.object(grader.subprocess, "Popen", side_effect=popen), patch.object(grader, "communicate_or_kill", return_value=(0, False)):
                grades, _ = grader.grade_model_assertions(["codex"], case, "answer", root, 1, 3.0, "m")
            schema = Path(commands[0][commands[0].index("--output-schema") + 1])
            self.assertEqual(json.loads(schema.read_text(encoding="utf-8"))["type"], "object")
            prompt = (root / "model-grader/prompt.txt").read_text(encoding="utf-8")
            self.assertIn("complete response text", prompt)
            self.assertIn("verified independently by the runner", prompt)
        self.assertEqual(grades["a"]["outcome"], "pass")

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); fake_home = root / "user"; auth = fake_home / ".codex/auth.json"
            auth.parent.mkdir(parents=True); auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"; home.mkdir(parents=True); workspace.mkdir()
            def partial(_source, destination): Path(destination).write_text("partial", encoding="utf-8"); raise RuntimeError("copy")
            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError): runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_model_grader_partial_auth_copy_is_cleaned(self):
        case = {"id": "x", "prompt": "p", "expected": {"assertions": [{"id": "a", "statement": "A", "grader": "model", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); fake_home = root / "user"; auth = fake_home / ".codex/auth.json"
            auth.parent.mkdir(parents=True); auth.write_text("secret", encoding="utf-8")
            def partial(_source, destination): Path(destination).write_text("partial", encoding="utf-8"); raise RuntimeError("copy")
            with patch.object(grader.Path, "home", return_value=fake_home), patch.object(grader.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError): grader.grade_model_assertions(["codex"], case, "answer", root / "run", 1, 2.0, "m")
            self.assertFalse((root / "run/model-grader/home/auth.json").exists())

    def test_mocked_deterministic_run_and_exception_artifacts(self):
        case = {"id": "routes-test-first-known-fix", "kind": "routing", "critical": True, "prompt": "fix", "expected": {"activation": "required", "assertions": [{"id": "accepts-known-root-cause-test-first", "grader": "deterministic", "critical": True}]}}
        class FakeProcess: returncode = 0; pid = 1
        def popen(command, **kwargs):
            skill = Path(kwargs["env"]["CODEX_HOME"]) / "skills/tdd/SKILL.md"
            event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": skill.read_text(encoding="utf-8"), "exit_code": 0}}
            kwargs["stdout"].write((json.dumps(event) + "\n").encode()); kwargs["stdout"].flush(); Path(command[command.index("-o") + 1]).write_text("plan", encoding="utf-8"); return FakeProcess()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); skill = root / "snapshot/skills/tdd/SKILL.md"; skill.parent.mkdir(parents=True); skill.write_text("tdd", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen", side_effect=popen), patch.object(runner, "communicate_or_kill", return_value=(0, False)):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")
            self.assertEqual(result["graded"]["result"], "pass")
            try: raise RuntimeError("boom")
            except RuntimeError as exc: failed = runner.exception_result({**case, "expected": {"activation": "required", "assertions": [{"id": "m", "grader": "model", "critical": True}]}}, 2, root / "artifacts", "m", exc)
            self.assertTrue(Path(failed["model_grade"]).is_file())
        self.assertEqual(failed["graded"]["result"], "fail")

    def test_run_fails_independently_on_empty_final_or_cache_mutation(self):
        case = {"id": "routes-test-first-known-fix", "kind": "routing", "critical": True, "prompt": "fix", "expected": {"activation": "required", "assertions": [{"id": "accepts-known-root-cause-test-first", "grader": "deterministic", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); skill = root / "snapshot/skills/tdd/SKILL.md"; skill.parent.mkdir(parents=True); skill.write_text("tdd", encoding="utf-8")
            def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
                trace = run_root / "trace.jsonl"; trace.write_text("", encoding="utf-8")
                final = run_root / "final.txt"; final.write_text("", encoding="utf-8")
                stderr = run_root / "stderr.log"; stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]
            with patch.object(runner, "run_codex", side_effect=fake_run):
                empty = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")
            def mutating_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
                cache = workspace / "__pycache__"; cache.mkdir(); (cache / "x.pyc").write_bytes(b"x")
                skill_path = home / "skills/tdd/SKILL.md"
                event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill_path}", "aggregated_output": skill_path.read_text(encoding="utf-8"), "exit_code": 0}}
                trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
                final = run_root / "final.txt"; final.write_text("answer", encoding="utf-8")
                stderr = run_root / "stderr.log"; stderr.touch(); return 0, False, final, trace, stderr, ["codex"]
            with patch.object(runner, "run_codex", side_effect=mutating_run):
                mutated = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 2, 2.0, "m")
        for result in (empty, mutated):
            self.assertEqual(result["activation"], "unknown")
            self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_canonical_writer(self):
        def fake_run(_p, _s, _a, case, n, _t, _m):
            return {"case": case["id"], "run": n, "graded": {"activation": "pass", "result": "pass", "assertions": [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"} for row in case["expected"]["assertions"]]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); artifact, baseline = root / "artifacts", root / "attempt.yaml"
            argv = ["runner.py", "--model", "m", "--runs", "1", "--jobs", "1", "--case-id", "routes-test-first-known-fix", "--artifact-root", str(artifact), "--baseline-out", str(baseline), "--json"]
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer:
                code = runner.main()
        self.assertEqual(code, 0); self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest"); self.assertEqual(writer.call_args.kwargs["scope"], "targeted")
        report = writer.call_args.args[0]
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py"))
        self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))


if __name__ == "__main__": unittest.main()
