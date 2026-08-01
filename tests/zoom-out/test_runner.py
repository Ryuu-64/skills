import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("zoom_out_runner", ROOT / "evals/zoom-out/runner.py")
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)
grader = sys.modules["model_grader_support"]


class ZoomOutRunnerTests(unittest.TestCase):
    def test_parse_args_is_fixed_to_repository_inputs(self):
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

    def test_contract_drift_fails_closed(self):
        current = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}
        runner.require_current_contract(dict(current), current)
        with self.assertRaises(RuntimeError):
            runner.require_current_contract({**current, "cases_sha256": "changed"}, current)
        identity = {"fixtures_sha256": "a", "runner_sha256": "b"}
        runner.require_evaluation_identity(dict(identity), identity)
        with self.assertRaises(RuntimeError):
            runner.require_evaluation_identity({**identity, "fixtures_sha256": "changed"}, identity)

    def test_repository_fixtures_capture_static_and_dynamic_paths(self):
        static = runner.DEFAULT_FIXTURES / "builds-evidence-backed-map"
        dynamic = runner.DEFAULT_FIXTURES / "preserves-dynamic-caller-uncertainty"
        self.assertIn("service.place_order", (static / "checkout_entry.py").read_text(encoding="utf-8"))
        self.assertIn("self.inventory.reserve", (static / "order_service.py").read_text(encoding="utf-8"))
        self.assertIn("selected_handler", (dynamic / "runtime.py").read_text(encoding="utf-8"))
        self.assertIn("importlib", (dynamic / "plugin_registry.py").read_text(encoding="utf-8"))

    def test_fixture_copy_and_identity_share_the_same_exclusions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, destination = root / "source", root / "destination"
            source.mkdir()
            (source / "visible.py").write_text("value = 1\n", encoding="utf-8")
            substring = source / "not__pycache__data.py"
            substring.write_text("must be bound\n", encoding="utf-8")
            (source / "ignored.pyc").write_bytes(b"compiled")
            suffix_directory = source / "cache.pyc"
            suffix_directory.mkdir()
            (suffix_directory / "kept.txt").write_text("directory content\n", encoding="utf-8")
            cache = source / "__pycache__"
            cache.mkdir()
            (cache / "visible.cpython.pyc").write_bytes(b"cached")
            expected = runner.fixture_sha256(source)
            runner.copy_fixtures(source, destination)
            self.assertEqual(runner.fixture_sha256(destination), expected)
            self.assertTrue((destination / "visible.py").is_file())
            self.assertTrue((destination / substring.name).is_file())
            self.assertTrue((destination / "cache.pyc/kept.txt").is_file())
            self.assertFalse((destination / "ignored.pyc").exists())
            self.assertFalse((destination / "__pycache__").exists())
            substring.write_text("identity must change\n", encoding="utf-8")
            self.assertNotEqual(runner.fixture_sha256(source), expected)

    def test_external_fixture_symlink_stops_before_any_model_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixtures, external = root / "fixtures", root / "external"
            fixtures.mkdir()
            external.mkdir()
            (external / "secret.txt").write_text("outside\n", encoding="utf-8")
            try:
                (fixtures / "linked").symlink_to(external, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"symlink creation unavailable: {exc}")
            artifact = root / "artifacts"
            argv = [
                "runner.py", "--model", "m", "--runs", "1", "--jobs", "1",
                "--artifact-root", str(artifact), "--baseline-out", str(runner.DEFAULT_BASELINE),
            ]
            with patch.object(sys, "argv", argv), patch.object(
                runner, "DEFAULT_FIXTURES", fixtures
            ), patch.object(runner, "run_one") as model_run:
                with self.assertRaisesRegex(RuntimeError, "fixture symlinks are forbidden"):
                    runner.main()
            model_run.assert_not_called()
            self.assertFalse((artifact / "snapshot/fixtures").exists())

    def test_fixture_root_and_file_symlinks_stop_before_any_model_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.mkdir()
            (target / "fixture.txt").write_text("fixture\n", encoding="utf-8")
            root_link = root / "fixture-root-link"
            file_fixture = root / "file-fixture"
            file_fixture.mkdir()
            try:
                root_link.symlink_to(target, target_is_directory=True)
                (file_fixture / "linked.txt").symlink_to(target / "fixture.txt")
            except OSError as exc:
                self.skipTest(f"symlink creation unavailable: {exc}")
            for index, fixtures in enumerate((root_link, file_fixture), start=1):
                with self.subTest(fixtures=fixtures):
                    artifact = root / f"artifacts-{index}"
                    argv = [
                        "runner.py", "--model", "m", "--runs", "1", "--jobs", "1",
                        "--artifact-root", str(artifact),
                        "--baseline-out", str(runner.DEFAULT_BASELINE),
                    ]
                    with patch.object(sys, "argv", argv), patch.object(
                        runner, "DEFAULT_FIXTURES", fixtures
                    ), patch.object(runner, "run_one") as model_run:
                        with self.assertRaisesRegex(RuntimeError, "fixture symlinks are forbidden"):
                            runner.main()
                    model_run.assert_not_called()
                    self.assertFalse((artifact / "snapshot/fixtures").exists())

    def test_activation_and_access_guards_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "zoom-out/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("zoom skill", encoding="utf-8")
            valid = {
                "type": "item.completed",
                "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": "zoom skill", "exit_code": 0},
            }
            self.assertEqual(grader.first_skill_read([valid], installed, ("zoom-out",)), "zoom-out")
            spoof = {**valid, "item": {**valid["item"], "command": f"printf zoom; # {skill}"}}
            self.assertIsNone(grader.first_skill_read([spoof], installed, ("zoom-out",)))
            external = {"type": "item.completed", "item": {"type": "command_execution", "command": "cat /etc/passwd", "exit_code": 0}}
            self.assertTrue(grader.unauthorized_local_access([external], Path(tmp), {skill}))
            unknown_tool = {"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}}
            self.assertTrue(grader.unauthorized_local_access([unknown_tool], Path(tmp), {skill}))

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
                raise RuntimeError("copy failed")

            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(
                runner.shutil, "copy2", side_effect=partial
            ):
                with self.assertRaises(RuntimeError):
                    runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_routing_run_binds_model_timeout_and_read_only_result(self):
        case = {
            "id": "routes-code-region-placement", "kind": "routing", "critical": True,
            "prompt": "map it", "expected": {"activation": "required", "assertions": [
                {"id": "activates-for-region-placement", "grader": "deterministic", "critical": True}
            ]},
        }
        seen = {}

        class FakeProcess:
            returncode = 0
            pid = 1

        def popen(command, **kwargs):
            seen["command"] = command
            skill = Path(kwargs["env"]["CODEX_HOME"]) / "skills/zoom-out/SKILL.md"
            event = {
                "type": "item.completed",
                "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": skill.read_text(encoding="utf-8"), "exit_code": 0},
            }
            kwargs["stdout"].write((json.dumps(event) + "\n").encode())
            kwargs["stdout"].flush()
            Path(command[command.index("-o") + 1]).write_text("map", encoding="utf-8")
            return FakeProcess()

        def communicate(_process, *, input_data, timeout):
            seen["input"], seen["timeout"] = input_data, timeout
            return 0, False

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "snapshot/skills/zoom-out/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("zoom", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen", side_effect=popen), patch.object(
                runner, "communicate_or_kill", side_effect=communicate
            ):
                result = runner.run_one(["codex-custom"], root / "snapshot", root / "artifacts", case, 1, 4.5, "model-x")
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertEqual(seen["command"][0], "codex-custom")
        self.assertEqual(seen["command"][seen["command"].index("--model") + 1], "model-x")
        self.assertEqual(seen["timeout"], 4.5)
        self.assertIn(b"map it", seen["input"])

    def test_model_and_human_assertions_are_attached(self):
        case = {
            "id": "builds-evidence-backed-map", "kind": "behavior", "critical": True,
            "prompt": "map fixture", "expected": {"activation": "required", "assertions": [
                {"id": "covers-map-contract", "statement": "map", "grader": "model", "critical": True},
                {"id": "remains-read-only", "statement": "readonly", "grader": "human", "critical": True},
            ]},
        }

        def fake_run(_p, home, _workspace, _prompt, run_root, _timeout, _model):
            skill = home / "skills/zoom-out/SKILL.md"
            event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "aggregated_output": skill.read_text(encoding="utf-8"), "exit_code": 0}}
            trace = run_root / "trace.jsonl"
            trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
            final = run_root / "final.txt"
            final.write_text("evidence-backed map", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "snapshot/skills/zoom-out/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("zoom", encoding="utf-8")
            receipt = root / "grade.json"
            receipt.write_text("{}", encoding="utf-8")
            model_grade = ({"covers-map-contract": runner.evidence("pass", "direct")}, receipt)
            with patch.object(runner, "run_codex", side_effect=fake_run), patch.object(
                runner, "grade_model_assertions", return_value=model_grade
            ):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")
        rows = {row["id"]: row for row in result["graded"]["assertions"]}
        self.assertEqual(rows["covers-map-contract"]["outcome"], "pass")
        self.assertEqual(rows["remains-read-only"]["outcome"], "pass")
        self.assertIn("model_grade_sha256", result)

    def test_empty_final_and_cache_mutation_fail_independently(self):
        case = {
            "id": "routes-code-region-placement", "kind": "routing", "critical": True,
            "prompt": "map", "expected": {"activation": "required", "assertions": [
                {"id": "activates-for-region-placement", "grader": "deterministic", "critical": True}
            ]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "snapshot/skills/zoom-out/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("zoom", encoding="utf-8")

            def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
                trace = run_root / "trace.jsonl"
                trace.touch()
                final = run_root / "final.txt"
                final.touch()
                stderr = run_root / "stderr.log"
                stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=fake_run):
                empty = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")

            def mutating_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
                (workspace / "__pycache__").mkdir()
                (workspace / "__pycache__/x.pyc").write_bytes(b"x")
                skill_path = home / "skills/zoom-out/SKILL.md"
                event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill_path}", "aggregated_output": skill_path.read_text(encoding="utf-8"), "exit_code": 0}}
                trace = run_root / "trace.jsonl"
                trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
                final = run_root / "final.txt"
                final.write_text("answer", encoding="utf-8")
                stderr = run_root / "stderr.log"
                stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=mutating_run):
                mutated = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 2, 2.0, "m")
        for result in (empty, mutated):
            self.assertEqual(result["activation"], "unknown")
            self.assertEqual(result["graded"]["result"], "fail")

    def test_exception_writes_model_grade_receipt(self):
        case = {
            "id": "x", "kind": "behavior", "critical": True,
            "expected": {"activation": "required", "assertions": [
                {"id": "m", "grader": "model", "critical": True}
            ]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try:
                raise RuntimeError("boom")
            except RuntimeError as exc:
                result = runner.exception_result(case, 1, root, "m", exc)
            self.assertTrue(Path(result["model_grade"]).is_file())
            self.assertTrue((root / "x/run-1/run-meta.json").is_file())
        self.assertEqual(result["graded"]["result"], "fail")

    def test_fixture_drift_stops_before_any_model_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv = [
                "runner.py", "--model", "m", "--runs", "1", "--jobs", "1",
                "--artifact-root", str(root / "artifacts"),
                "--baseline-out", str(runner.DEFAULT_BASELINE),
            ]
            with patch.object(sys, "argv", argv), patch.object(
                runner, "evaluation_identity",
                side_effect=[
                    {"fixtures_sha256": "a", "runner_sha256": "b"},
                    {"fixtures_sha256": "changed", "runner_sha256": "b"},
                ],
            ), patch.object(runner, "run_one") as model_run:
                with self.assertRaisesRegex(RuntimeError, "changed before behavior execution"):
                    runner.main()
        model_run.assert_not_called()

    def test_main_wires_current_digest_and_canonical_identity(self):
        def fake_run(_p, _s, _a, case, run_number, _timeout, _model):
            return {
                "case": case["id"], "run": run_number,
                "graded": {"activation": "pass", "result": "pass", "assertions": [
                    {"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"}
                    for row in case["expected"]["assertions"]
                ]},
            }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact, baseline = root / "artifacts", root / "attempt.yaml"
            argv = [
                "runner.py", "--model", "m", "--runs", "1", "--jobs", "1",
                "--case-id", "routes-code-region-placement", "--artifact-root", str(artifact),
                "--baseline-out", str(baseline), "--json",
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
        self.assertEqual(report["snapshot"]["fixtures_sha256"], runner.fixture_sha256(runner.DEFAULT_FIXTURES))
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py"))
        self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            runner.shutil.copytree(runner.DEFAULT_SKILL, repo / "zoom-out")
            eval_root = repo / "evals/zoom-out"
            (eval_root / "baselines").mkdir(parents=True)
            runner.shutil.copy2(runner.DEFAULT_CASES, eval_root / "cases.yaml")
            runner.copy_fixtures(runner.DEFAULT_FIXTURES, eval_root / "fixtures")
            runner.shutil.copy2(Path(runner.__file__), eval_root / "runner.py")
            attempt_path = eval_root / "baselines/latest-attempt.yaml"
            canonical = runner.write_canonical_baseline(
                report, repo_root=repo, skill_name="zoom-out",
                artifact_root=eval_root / "artifacts/mock-run", baseline_out=attempt_path,
                scope="targeted",
            )
            serialized = runner.yaml_module().safe_load(attempt_path.read_text(encoding="utf-8"))
        self.assertEqual(serialized, canonical)
        self.assertEqual(serialized["evidence"]["fixtures_sha256"], report["snapshot"]["fixtures_sha256"])
        self.assertEqual(serialized["evidence"]["runner_sha256"], report["runner"]["source_sha256"])
        self.assertFalse(any("fixtures snapshot" in blocker or "runner source" in blocker for blocker in serialized["gate"]["blockers"]))


if __name__ == "__main__":
    unittest.main()
