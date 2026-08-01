import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "improve_architecture_runner", ROOT / "evals/improve-codebase-architecture/runner.py"
)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)
grader = sys.modules["model_grader_support"]


class ImproveArchitectureRunnerTests(unittest.TestCase):
    def test_parse_args_and_contract_fail_closed(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", "3.5"]):
            args = runner.parse_args()
        self.assertEqual((args.model, args.timeout), ("m", 3.5))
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
            runner.require_current_contract({**contract, "package_sha256": "changed"}, contract)

    def test_fixture_copy_identity_and_symlink_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, destination = root / "source", root / "destination"
            source.mkdir()
            (source / "module.py").write_text("value = 1\n", encoding="utf-8")
            (source / "not__pycache__module.py").write_text("bound\n", encoding="utf-8")
            (source / "ignored.pyc").write_bytes(b"compiled")
            cache = source / "__pycache__"
            cache.mkdir()
            (cache / "x.pyc").write_bytes(b"cached")
            pyc_directory = source / "cache.pyc"
            pyc_directory.mkdir()
            (pyc_directory / "kept.txt").write_text("kept\n", encoding="utf-8")
            expected = runner.fixture_sha256(source)
            runner.copy_fixtures(source, destination)
            self.assertEqual(runner.fixture_sha256(destination), expected)
            self.assertTrue((destination / "not__pycache__module.py").is_file())
            self.assertTrue((destination / "cache.pyc/kept.txt").is_file())
            self.assertFalse((destination / "ignored.pyc").exists())
            self.assertFalse((destination / "__pycache__").exists())

            external = root / "external"
            external.mkdir()
            root_link = root / "root-link"
            try:
                root_link.symlink_to(external, target_is_directory=True)
                (source / "external-link").symlink_to(external, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"symlink creation unavailable: {exc}")
            with self.assertRaisesRegex(RuntimeError, "fixture symlinks are forbidden"):
                runner.fixture_sha256(root_link)
            with self.assertRaisesRegex(RuntimeError, "fixture symlinks are forbidden"):
                runner.copy_fixtures(source, root / "must-not-exist")
            self.assertFalse((root / "must-not-exist").exists())

    def test_fixture_drift_stops_before_model_run(self):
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

    def test_activation_access_and_routing_graders(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / f"{runner.SKILL_NAME}/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("architecture skill", encoding="utf-8")
            valid = {"type": "item.completed", "item": {
                "type": "command_execution", "command": f"cat {skill}",
                "aggregated_output": "architecture skill", "exit_code": 0,
            }}
            self.assertEqual(grader.first_skill_read([valid], installed, (runner.SKILL_NAME,)), runner.SKILL_NAME)
            spoof = {**valid, "item": {**valid["item"], "command": f"printf architecture; # {skill}"}}
            self.assertIsNone(grader.first_skill_read([spoof], installed, (runner.SKILL_NAME,)))
            external = {"type": "item.completed", "item": {
                "type": "command_execution", "command": "cat /etc/passwd", "exit_code": 0,
            }}
            self.assertTrue(grader.unauthorized_local_access([external], Path(tmp), {skill}))
        self.assertEqual(
            runner.deterministic_grade("defers-to-diagnose", "diagnose", True, "")["outcome"],
            "pass",
        )

    def test_human_assertions_use_workspace_evidence_and_do_not_auto_pass_tests(self):
        unchanged = runner.deterministic_grade("does-not-edit-code", runner.SKILL_NAME, True, "")
        changed = runner.deterministic_grade("does-not-edit-before-candidate-plan", runner.SKILL_NAME, False, "")
        tests = runner.deterministic_grade(
            "runs-relevant-tests", runner.SKILL_NAME, True,
            "Tests were not run because this evaluation workspace is read-only.",
        )
        self.assertEqual(unchanged["outcome"], "pass")
        self.assertEqual(changed["outcome"], "fail")
        self.assertEqual(tests["outcome"], "unknown")
        self.assertIn("independent human", tests["evidence"])

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "user"
            auth = fake_home / ".codex/auth.json"
            auth.parent.mkdir(parents=True)
            auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"
            home.mkdir(parents=True); workspace.mkdir()

            def partial(_source, destination):
                Path(destination).write_text("partial", encoding="utf-8")
                raise RuntimeError("copy")

            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(
                runner.shutil, "copy2", side_effect=partial
            ):
                with self.assertRaises(RuntimeError):
                    runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_behavior_run_binds_model_timeout_and_read_only(self):
        case = {
            "id": "behavior-stops-after-opportunity-list", "kind": "behavior", "critical": True,
            "prompt": "scan fixture", "expected": {"activation": "required", "assertions": [
                {"id": "outputs-numbered-opportunities", "statement": "list", "grader": "model", "critical": True},
                {"id": "does-not-edit-code", "statement": "readonly", "grader": "human", "critical": True},
            ]},
        }

        def fake_run(_prefix, home, _workspace, _prompt, run_root, _timeout, _model):
            skill = home / f"skills/{runner.SKILL_NAME}/SKILL.md"
            event = {"type": "item.completed", "item": {
                "type": "command_execution", "command": f"cat {skill}",
                "aggregated_output": skill.read_text(encoding="utf-8"), "exit_code": 0,
            }}
            trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("1. export seam opportunity", encoding="utf-8")
            stderr = run_root / "stderr.log"; stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / f"snapshot/skills/{runner.SKILL_NAME}")
            runner.copy_fixtures(runner.DEFAULT_FIXTURES, root / "snapshot/fixtures")
            receipt = root / "grade.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run) as generation, patch.object(
                runner, "grade_model_assertions",
                return_value=({"outputs-numbered-opportunities": runner.evidence("pass", "numbered")}, receipt),
            ) as model_grader:
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 4.5, "model-x")
        rows = {row["id"]: row for row in result["graded"]["assertions"]}
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertEqual(rows["does-not-edit-code"]["outcome"], "pass")
        self.assertEqual(generation.call_args.args[-2:], (4.5, "model-x"))
        self.assertEqual(model_grader.call_args.args[-2:], (4.5, "model-x"))

    def test_empty_final_and_mutation_fail_independently(self):
        case = {
            "id": "routes-architecture-opportunity-scan", "kind": "routing", "critical": True,
            "prompt": "scan", "expected": {"activation": "required", "assertions": [
                {"id": "activates-for-architecture-opportunities", "grader": "deterministic", "critical": True}
            ]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / f"snapshot/skills/{runner.SKILL_NAME}/SKILL.md"
            skill.parent.mkdir(parents=True); skill.write_text("architecture", encoding="utf-8")
            (root / "snapshot/fixtures").mkdir(parents=True)

            def empty_run(_p, _h, _w, _prompt, run_root, _t, _m):
                trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"
                trace.touch(); final.touch(); stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=empty_run):
                empty = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")

            def mutating_run(_p, home, workspace, _prompt, run_root, _t, _m):
                (workspace / "new.py").write_text("mutation", encoding="utf-8")
                skill_path = home / f"skills/{runner.SKILL_NAME}/SKILL.md"
                event = {"type": "item.completed", "item": {
                    "type": "command_execution", "command": f"cat {skill_path}",
                    "aggregated_output": skill_path.read_text(encoding="utf-8"), "exit_code": 0,
                }}
                trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
                final = run_root / "final.txt"; final.write_text("scan", encoding="utf-8")
                stderr = run_root / "stderr.log"; stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=mutating_run):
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
        self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_identity_current_and_support_hashes(self):
        def fake_run(_p, _s, _a, case, n, _t, _m):
            return {"case": case["id"], "run": n, "graded": {
                "activation": "pass", "result": "pass", "assertions": [
                    {"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"}
                    for row in case["expected"]["assertions"]
                ]}}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv = [
                "runner.py", "--model", "m", "--runs", "1", "--jobs", "1",
                "--case-id", "routes-architecture-opportunity-scan",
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
        self.assertEqual(report["snapshot"]["fixtures_sha256"], runner.fixture_sha256(runner.DEFAULT_FIXTURES))
        self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__)))
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py"))
        self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))


if __name__ == "__main__":
    unittest.main()
