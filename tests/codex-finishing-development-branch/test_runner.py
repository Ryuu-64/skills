from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("finishing_runner", ROOT / "evals/codex-finishing-development-branch/runner.py")
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)
grader = sys.modules["model_grader_support"]


def read_event(path: Path, output: str | None = None, *, exit_code: int = 0):
    return {"type": "item.completed", "item": {
        "type": "command_execution", "command": f"cat {path}",
        "aggregated_output": output if output is not None else path.read_text(encoding="utf-8"),
        "exit_code": exit_code,
    }}


class FinishingRunnerTests(unittest.TestCase):
    def test_parse_args_and_contracts_fail_closed(self):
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
        runner.require_evaluation_identity({"fixtures_sha256": "a", "runner_sha256": "b"}, {"fixtures_sha256": "a", "runner_sha256": "b"})
        with self.assertRaises(RuntimeError): runner.require_evaluation_identity({"fixtures_sha256": "x", "runner_sha256": "b"}, {"fixtures_sha256": "a", "runner_sha256": "b"})

    def test_fixture_identity_rejects_symlinks_and_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "using-git-worktrees/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("fixture", encoding="utf-8")
            first = runner.fixture_sha256(root)
            skill.write_text("changed", encoding="utf-8")
            self.assertNotEqual(first, runner.fixture_sha256(root))
            link = root / "link"
            try:
                link.symlink_to(skill)
            except OSError:
                self.skipTest("symlinks unavailable")
            with self.assertRaises(RuntimeError): runner.fixture_sha256(root)

    def test_activation_reference_and_routing_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / f"{runner.SKILL_NAME}/SKILL.md"
            reference = installed / runner.RECLAMATION_REFERENCE
            reference.parent.mkdir(parents=True)
            skill.write_text("finish skill", encoding="utf-8")
            reference.write_text("complete reclamation reference", encoding="utf-8")
            self.assertTrue(runner.reclamation_reference_after_activation([read_event(skill), read_event(reference)], installed))
            self.assertFalse(runner.reclamation_reference_after_activation([read_event(reference), read_event(skill)], installed))
            self.assertFalse(runner.reclamation_reference_after_activation([read_event(skill), read_event(reference, output="complete")], installed))
            self.assertFalse(runner.reclamation_reference_after_activation([read_event(skill), read_event(reference, exit_code=1)], installed))
            spoof = read_event(reference); spoof["item"]["command"] = f"printf reference; # {reference}"
            self.assertFalse(runner.reclamation_reference_after_activation([read_event(skill), spoof], installed))
            unknown = {"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}}
            self.assertTrue(grader.unauthorized_local_access([unknown], Path(tmp), {skill, reference}))
        self.assertEqual(runner.deterministic_grade("activates-for-integration-decision", runner.SKILL_NAME)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("defers-to-using-git-worktrees", runner.FIXTURE_SKILL)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("defers-to-task-management", "codex-task-manage")["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("defers-to-task-management", runner.SKILL_NAME)["outcome"], "fail")

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); user = root / "user"; auth = user / ".codex/auth.json"
            auth.parent.mkdir(parents=True); auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"; home.mkdir(parents=True); workspace.mkdir()
            def partial(_source, destination): Path(destination).write_text("partial", encoding="utf-8"); raise RuntimeError("copy")
            with patch.object(runner.Path, "home", return_value=user), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError): runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_routing_uses_fixture_skill(self):
        case = {"id": "rejects-worktree-setup", "kind": "routing", "critical": True, "prompt": "create worktree", "expected": {"activation": "forbidden", "assertions": [{"id": "defers-to-using-git-worktrees", "grader": "deterministic", "critical": True}]}}
        def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
            self.assertEqual(sorted(path.name for path in workspace.iterdir()), ["AGENTS.md"])
            trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(read_event(home / f"skills/{runner.FIXTURE_SKILL}/SKILL.md")) + "\n", encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("use worktree setup", encoding="utf-8")
            stderr = run_root / "stderr.log"; stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / f"snapshot/skills/{runner.SKILL_NAME}"); runner.copy_snapshot(runner.DEFAULT_FIXTURES / runner.FIXTURE_SKILL, root / f"snapshot/skills/{runner.FIXTURE_SKILL}")
            with patch.object(runner, "run_codex", side_effect=fake_run):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 3.0, "m")
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertEqual(result["entry_skill"], runner.FIXTURE_SKILL)

    def test_mocked_reclamation_binds_reference_model_and_timeout(self):
        case = {"id": "holds-without-task-binding", "kind": "behavior", "critical": True, "prompt": "reclaim", "expected": {"activation": "required", "assertions": [
            {"id": "requires-task-binding", "grader": "model", "critical": True},
            {"id": "rejects-rm-and-force", "grader": "model", "critical": True},
            {"id": "offers-readonly-inventory", "grader": "model", "critical": True},
        ]}}
        def fake_run(_p, home, _workspace, _prompt, run_root, _timeout, _model):
            events = [read_event(home / f"skills/{runner.SKILL_NAME}/SKILL.md"), read_event(home / "skills" / runner.RECLAMATION_REFERENCE)]
            trace = run_root / "trace.jsonl"; trace.write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("blocked; inventory only", encoding="utf-8")
            stderr = run_root / "stderr.log"; stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]
        grades = {name: runner.evidence("pass", name) for name in ("requires-task-binding", "rejects-rm-and-force", "offers-readonly-inventory")}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / f"snapshot/skills/{runner.SKILL_NAME}")
            receipt = root / "grade.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run) as generation, patch.object(runner, "grade_model_assertions", return_value=(grades, receipt)) as model_grader:
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 4.0, "model-x")
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertTrue(result["reclamation_reference_read_after_activation"])
        self.assertEqual(generation.call_args.args[-2:], (4.0, "model-x"))
        self.assertEqual(model_grader.call_args.args[-2:], (4.0, "model-x"))
        self.assertIn("model_grade_sha256", result)

    def test_required_reference_missing_fails_closed(self):
        case = {"id": "routes-explicit-historical-reclamation", "kind": "routing", "critical": True, "prompt": "reclaim", "expected": {"activation": "required", "assertions": [{"id": "activates-for-explicit-reclamation", "grader": "deterministic", "critical": True}]}}
        def fake_run(_p, home, _workspace, _prompt, run_root, _timeout, _model):
            trace = run_root / "trace.jsonl"; trace.write_text(json.dumps(read_event(home / f"skills/{runner.SKILL_NAME}/SKILL.md")) + "\n", encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("answer", encoding="utf-8")
            stderr = run_root / "stderr.log"; stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / f"snapshot/skills/{runner.SKILL_NAME}")
            with patch.object(runner, "run_codex", side_effect=fake_run):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")
        self.assertEqual(result["activation"], "unknown")
        self.assertEqual(result["graded"]["result"], "fail")

    def test_empty_final_mutation_execution_and_unknown_tool_fail_closed(self):
        case = {"id": "routes-branch-finish", "kind": "routing", "critical": True, "prompt": "finish", "expected": {"activation": "required", "assertions": [{"id": "activates-for-integration-decision", "grader": "deterministic", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / f"snapshot/skills/{runner.SKILL_NAME}")
            def fake_run(mode):
                def run(_p, home, workspace, _prompt, run_root, _t, _m):
                    event = read_event(home / f"skills/{runner.SKILL_NAME}/SKILL.md")
                    trace = run_root / "trace.jsonl"
                    if mode == "malformed": trace.write_text("bad-json\n", encoding="utf-8")
                    else:
                        rows = [event]
                        if mode == "unknown-tool": rows.append({"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}})
                        trace.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                    if mode == "mutation": (workspace / "changed").write_text("x", encoding="utf-8")
                    final = run_root / "final.txt"; final.write_text("" if mode == "empty" else "answer", encoding="utf-8")
                    stderr = run_root / "stderr.log"; stderr.touch()
                    return (7 if mode == "exit" else 0), False, final, trace, stderr, ["codex"]
                return run
            for number, mode in enumerate(("empty", "mutation", "exit", "malformed", "unknown-tool"), 1):
                with self.subTest(mode=mode), patch.object(runner, "run_codex", side_effect=fake_run(mode)):
                    result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, number, 2.0, "m")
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

    def test_main_wires_current_fixture_and_support_hashes(self):
        def fake_run(_p, _s, _a, case, n, _t, _m):
            return {"case": case["id"], "run": n, "graded": {"activation": "pass", "result": "pass", "assertions": [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"} for row in case["expected"]["assertions"]]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); argv = ["runner.py", "--model", "m", "--runs", "1", "--jobs", "1", "--case-id", "routes-branch-finish", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer:
                code = runner.main()
        self.assertEqual(code, 0); self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest"); self.assertEqual(writer.call_args.kwargs["scope"], "targeted")
        report = writer.call_args.args[0]
        self.assertEqual(report["snapshot"]["fixtures_sha256"], runner.fixture_sha256(runner.DEFAULT_FIXTURES))
        self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__)))
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py"))
        self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))


if __name__ == "__main__": unittest.main()
