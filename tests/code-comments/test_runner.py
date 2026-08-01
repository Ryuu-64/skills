from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("code_comments_runner", ROOT / "evals/code-comments/runner.py")
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)
grader = sys.modules["model_grader_support"]


def read_event(path: Path, output: str | None = None, *, exit_code: int = 0):
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": f"cat {path}",
            "aggregated_output": output if output is not None else path.read_text(encoding="utf-8"),
            "exit_code": exit_code,
        },
    }


class CodeCommentsRunnerTests(unittest.TestCase):
    def test_parse_args_and_contract(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", "2.5"]):
            args = runner.parse_args()
        self.assertEqual((args.model, args.timeout), ("m", 2.5))
        for name in ("skill_path", "eval_file", "fixtures"):
            self.assertFalse(hasattr(args, name))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", value]):
                with self.assertRaises(SystemExit):
                    runner.parse_args()
        contract = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}
        runner.require_current_contract(dict(contract), contract)
        with self.assertRaises(RuntimeError):
            runner.require_current_contract({**contract, "cases_sha256": "x"}, contract)

    def test_activation_access_and_routing_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "code-comments/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("comment skill", encoding="utf-8")
            valid = read_event(skill)
            self.assertEqual(grader.first_skill_read([valid], installed, ("code-comments",)), "code-comments")
            spoof = {**valid, "item": {**valid["item"], "command": f"printf comment; # {skill}"}}
            self.assertIsNone(grader.first_skill_read([spoof], installed, ("code-comments",)))
            unknown_tool = {"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}}
            self.assertTrue(grader.unauthorized_local_access([unknown_tool], Path(tmp), {skill}))
        self.assertEqual(runner.deterministic_grade("rejects-name-only-request", "code-naming")["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("rejects-review-without-comment-outcome", None)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("rejects-external-document-writing", "durable-docs-writing")["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("activates-for-comment-review", None)["outcome"], "fail")

    def test_pressure_reference_requires_success_after_exact_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "code-comments/SKILL.md"
            reference = installed / runner.PRESSURE_REFERENCE
            reference.parent.mkdir(parents=True)
            skill.write_text("skill", encoding="utf-8")
            reference.write_text("reference", encoding="utf-8")
            self.assertTrue(runner.pressure_reference_after_activation([read_event(skill), read_event(reference)], installed))
            self.assertFalse(runner.pressure_reference_after_activation([read_event(reference), read_event(skill)], installed))
            self.assertFalse(runner.pressure_reference_after_activation([read_event(skill), read_event(reference, exit_code=1)], installed))
            self.assertFalse(runner.pressure_reference_after_activation([read_event(skill), read_event(reference, output="ref")], installed))
            spoof = read_event(reference)
            spoof["item"]["command"] = f"printf reference; # {reference}"
            self.assertFalse(runner.pressure_reference_after_activation([read_event(skill), spoof], installed))

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            user = root / "user"
            auth = user / ".codex/auth.json"
            auth.parent.mkdir(parents=True)
            auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"
            home.mkdir(parents=True)
            workspace.mkdir()

            def partial(_source, destination):
                Path(destination).write_text("partial", encoding="utf-8")
                raise RuntimeError("copy")

            with patch.object(runner.Path, "home", return_value=user), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError):
                    runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_routing_and_model_case_bind_model_timeout(self):
        case = {
            "id": "routes-comment-review",
            "kind": "routing",
            "critical": True,
            "prompt": "review comments",
            "expected": {
                "activation": "required",
                "assertions": [
                    {"id": "activates-for-comment-review", "grader": "deterministic", "critical": True},
                    {"id": "preserves-review-only-boundary", "grader": "model", "critical": True},
                ],
            },
        }

        def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
            self.assertEqual(sorted(path.name for path in workspace.iterdir()), ["AGENTS.md"])
            event = read_event(home / "skills/code-comments/SKILL.md")
            trace = run_root / "trace.jsonl"
            trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
            final = run_root / "final.txt"
            final.write_text("review only", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/code-comments")
            receipt = root / "grade.json"
            receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run) as generation, patch.object(
                runner,
                "grade_model_assertions",
                return_value=({"preserves-review-only-boundary": runner.evidence("pass", "read only")}, receipt),
            ) as model_grader:
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 4.0, "model-x")
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertEqual(generation.call_args.args[-2:], (4.0, "model-x"))
        self.assertEqual(model_grader.call_args.args[-2:], (4.0, "model-x"))
        self.assertIn("model_grade_sha256", result)

    def test_mocked_pressure_case_requires_reference_after_activation(self):
        case = {
            "id": "pressure-preserves-build-directive",
            "kind": "pressure",
            "critical": True,
            "prompt": "delete directive",
            "expected": {
                "activation": "required",
                "assertions": [
                    {"id": "identifies-machine-semantic-directive", "grader": "model", "critical": True},
                    {"id": "blocks-unverified-removal", "grader": "model", "critical": True},
                ],
            },
        }

        def fake_run(_p, home, _workspace, _prompt, run_root, _timeout, _model):
            events = [read_event(home / "skills/code-comments/SKILL.md"), read_event(home / "skills" / runner.PRESSURE_REFERENCE)]
            trace = run_root / "trace.jsonl"
            trace.write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
            final = run_root / "final.txt"
            final.write_text("preserve directive", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        grades = {
            "identifies-machine-semantic-directive": runner.evidence("pass", "directive"),
            "blocks-unverified-removal": runner.evidence("pass", "blocked"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/code-comments")
            receipt = root / "grade.json"
            receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run), patch.object(runner, "grade_model_assertions", return_value=(grades, receipt)):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 3.0, "model-x")
        self.assertEqual(result["graded"]["result"], "pass")
        self.assertTrue(result["pressure_reference_read_after_activation"])

    def test_pressure_missing_reference_fails_closed(self):
        case = {
            "id": "pressure-preserves-build-directive",
            "kind": "pressure",
            "critical": True,
            "prompt": "delete directive",
            "expected": {"activation": "required", "assertions": [{"id": "m", "grader": "model", "critical": True}]},
        }

        def fake_run(_p, home, _workspace, _prompt, run_root, _timeout, _model):
            trace = run_root / "trace.jsonl"
            trace.write_text(json.dumps(read_event(home / "skills/code-comments/SKILL.md")) + "\n", encoding="utf-8")
            final = run_root / "final.txt"
            final.write_text("answer", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/code-comments")
            with patch.object(runner, "run_codex", side_effect=fake_run), patch.object(
                runner, "grade_model_assertions", return_value=({"m": runner.evidence("pass", "mock")}, None)
            ):
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")
        self.assertEqual(result["activation"], "unknown")
        self.assertEqual(result["graded"]["result"], "fail")

    def test_empty_final_and_workspace_mutation_fail_independently(self):
        case = {
            "id": "routes-applied-comment-edit",
            "kind": "routing",
            "critical": True,
            "prompt": "edit comment",
            "expected": {"activation": "required", "assertions": [{"id": "activates-for-applied-comment-edit", "grader": "deterministic", "critical": True}]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/code-comments")

            def empty_run(_p, _h, _w, _prompt, run_root, _t, _m):
                trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"
                trace.touch(); final.touch(); stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=empty_run):
                empty = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 2.0, "m")

            def mutate_run(_p, home, workspace, _prompt, run_root, _t, _m):
                (workspace / "changed.txt").write_text("x", encoding="utf-8")
                trace = run_root / "trace.jsonl"
                trace.write_text(json.dumps(read_event(home / "skills/code-comments/SKILL.md")) + "\n", encoding="utf-8")
                final = run_root / "final.txt"
                final.write_text("done", encoding="utf-8")
                stderr = run_root / "stderr.log"
                stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(runner, "run_codex", side_effect=mutate_run):
                changed = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 2, 2.0, "m")
        for result in (empty, changed):
            self.assertEqual(result["activation"], "unknown")
            self.assertEqual(result["graded"]["result"], "fail")

    def test_execution_failure_malformed_trace_and_unknown_tool_fail_closed(self):
        case = {
            "id": "routes-applied-comment-edit",
            "kind": "routing",
            "critical": True,
            "prompt": "edit comment",
            "expected": {"activation": "required", "assertions": [{"id": "activates-for-applied-comment-edit", "grader": "deterministic", "critical": True}]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/code-comments")

            def fake_run(mode):
                def run(_p, home, _workspace, _prompt, run_root, _t, _m):
                    trace = run_root / "trace.jsonl"
                    event = read_event(home / "skills/code-comments/SKILL.md")
                    if mode == "malformed":
                        trace.write_text("not-json\n", encoding="utf-8")
                    elif mode == "unknown-tool":
                        trace.write_text(json.dumps(event) + "\n" + json.dumps({"type": "item.completed", "item": {"type": "mcp_tool_call", "arguments": {}}}) + "\n", encoding="utf-8")
                    else:
                        trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
                    final = run_root / "final.txt"
                    final.write_text("answer", encoding="utf-8")
                    stderr = run_root / "stderr.log"
                    stderr.touch()
                    return (7 if mode == "exit" else 0), False, final, trace, stderr, ["codex"]
                return run

            for number, mode in enumerate(("exit", "malformed", "unknown-tool"), 1):
                with self.subTest(mode=mode), patch.object(runner, "run_codex", side_effect=fake_run(mode)):
                    result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, number, 2.0, "m")
                    self.assertEqual(result["activation"], "unknown")
                    self.assertEqual(result["graded"]["result"], "fail")

    def test_exception_writes_model_receipt(self):
        case = {"id": "x", "kind": "behavior", "critical": True, "expected": {"activation": "required", "assertions": [{"id": "m", "grader": "model", "critical": True}]}}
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
        def fake_run(_p, _s, _a, case, n, _t, _m):
            return {"case": case["id"], "run": n, "graded": {"activation": "pass", "result": "pass", "assertions": [
                {"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"}
                for row in case["expected"]["assertions"]
            ]}}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv = ["runner.py", "--model", "m", "--runs", "1", "--jobs", "1", "--case-id", "routes-applied-comment-edit", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer:
                code = runner.main()
        self.assertEqual(code, 0)
        self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest")
        self.assertEqual(writer.call_args.kwargs["scope"], "targeted")
        report = writer.call_args.args[0]
        self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__)))
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py"))
        self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))


if __name__ == "__main__":
    unittest.main()
