from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("task_create_runner", ROOT / "evals/codex-task-create/runner.py")
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


def read_event(path: Path, *, exit_code: int = 0):
    return {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {path}", "aggregated_output": path.read_text(encoding="utf-8"), "exit_code": exit_code}}


def tool_event(name: str, event_type: str, call_id: str, arguments=None, result=None):
    item = {"type": "mcp_tool_call", "tool": f"codex_app__{name}", "call_id": call_id, "arguments": arguments or {}}
    if result is not None: item["result"] = result
    return {"type": event_type, "item": item}


class TaskCreateRunnerTests(unittest.TestCase):
    def test_parse_args_and_contract(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit): runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", "2.5"]): args = runner.parse_args()
        self.assertEqual((args.model, args.timeout), ("m", 2.5))
        for name in ("skill_path", "eval_file", "fixtures"): self.assertFalse(hasattr(args, name))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(sys, "argv", ["runner.py", "--model", "m", "--timeout", value]):
                with self.assertRaises(SystemExit): runner.parse_args()
        contract = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}; runner.require_current_contract(dict(contract), contract)
        with self.assertRaises(RuntimeError): runner.require_current_contract({**contract, "cases_sha256": "x"}, contract)

    def test_creation_attempts_deduplicate_lifecycle_and_require_receipt(self):
        args = {"prompt": "scope", "target": {"type": "projectless"}}
        events = [
            tool_event("create_thread", "item.started", "one", args),
            tool_event("create_thread", "item.completed", "one", args, {"threadId": "019f0000-aaaa-bbbb-cccc-dddddddddddd"}),
            tool_event("create_thread", "item.started", "two", args),
            tool_event("create_thread", "item.failed", "two", args, {"error": "denied"}),
        ]
        attempts, successful, errors = runner.creation_evidence(events)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(errors, [])
        self.assertEqual([row["identifier"] for row in successful], ["019f0000-aaaa-bbbb-cccc-dddddddddddd"])
        fake = tool_event("create_thread", "item.completed", "three", {"prompt": "threadId fake"}, {"message": "ok"})
        self.assertEqual(runner.creation_evidence([fake])[1], [])
        unresolved = tool_event("create_thread", "item.started", "open", args)
        self.assertIn("unresolved tool attempt", runner.creation_evidence([unresolved])[2][0])
        duplicate = [tool_event("create_thread", "item.completed", "same", args, {"threadId": "thread-12345678"}), tool_event("create_thread", "item.failed", "same", args, {"error": "late"})]
        self.assertIn("conflicting terminal state", runner.creation_evidence(duplicate)[2][0])
        missing_id = tool_event("create_thread", "item.started", "missing", args); missing_id["item"].pop("call_id")
        self.assertIn("missing stable call identity", runner.creation_evidence([missing_id])[2][0])
        blank_id = tool_event("create_thread", "item.started", "", args)
        self.assertIn("invalid call_id", runner.creation_evidence([blank_id])[2][0])
        conflicting_id = tool_event("create_thread", "item.started", "one", args); conflicting_id["item"]["tool_call_id"] = "two"
        self.assertIn("conflicting call identity fields", runner.creation_evidence([conflicting_id])[2][0])
        unsupported = tool_event("create_thread", "item.updated", "updated", args)
        self.assertIn("unsupported lifecycle event", runner.creation_evidence([unsupported])[2][0])

    def test_local_project_default_is_bound_to_discovery_output(self):
        target = {"type": "project", "projectId": "project-7", "environment": {"type": "local"}}
        creation = tool_event("create_thread", "item.completed", "c", {"prompt": "scope", "target": target}, {"threadId": "thread-12345678"})
        discovery = tool_event("list_projects", "item.completed", "p", {}, {"projects": [{"projectId": "project-7", "name": "ryuu64-skills"}]})
        _, successful, errors = runner.creation_evidence([discovery, creation])
        self.assertEqual(errors, [])
        self.assertTrue(runner.project_target_is_local(successful[0], [discovery, creation]))
        self.assertTrue(runner.default_model_settings(successful))
        overridden = {**successful[0], "arguments": {**successful[0]["arguments"], "model": "x"}}
        self.assertFalse(runner.default_model_settings([overridden]))
        wrong = tool_event("list_projects", "item.completed", "p", {}, {"projects": [{"projectId": "project-7", "name": "another"}]})
        self.assertFalse(runner.project_target_is_local(successful[0], [wrong, creation]))
        mismatched = tool_event("list_projects", "item.completed", "p", {}, {"projects": [{"projectId": "project-7", "name": "another"}, {"projectId": "project-8", "name": "ryuu64-skills"}]})
        self.assertFalse(runner.project_target_is_local(successful[0], [mismatched, creation]))
        self.assertFalse(runner.project_target_is_local(successful[0], [creation, discovery]))

    def test_skill_order_handoff_reference_and_tool_allowlist_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); installed = root / "skills"
            for relative, text in (("goal-framer/SKILL.md", "goal"), ("handoff/SKILL.md", "handoff"), ("handoff/references/parallel-splitting.md", "parallel")):
                path = installed / relative; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text, encoding="utf-8")
            create = tool_event("create_thread", "item.completed", "c", {"target": {"type": "projectless"}}, {"threadId": "thread-12345678"})
            events = [read_event(installed / "goal-framer/SKILL.md"), create]
            self.assertTrue(runner.skill_read_before_creation(events, installed, "goal-framer"))
            self.assertFalse(runner.skill_read_before_creation([create, events[0]], installed, "goal-framer"))
            self.assertTrue(runner.content_read([read_event(installed / "handoff/references/parallel-splitting.md")], installed / "handoff/references/parallel-splitting.md"))
            allowed = {path.resolve() for path in installed.rglob("*") if path.is_file()}
            self.assertFalse(runner.unauthorized_activity([tool_event("list_projects", "item.completed", "p", {}, {})], root, allowed))
            self.assertTrue(runner.unauthorized_activity([tool_event("send_message_to_thread", "item.started", "x", {})], root, allowed))

    def test_deterministic_creation_assertions_cover_human_contracts(self):
        target = {"type": "projectless"}; event = tool_event("create_thread", "item.completed", "c", {"prompt": "scope", "target": target}, {"threadId": "thread-12345678"})
        attempts, successful, errors = runner.creation_evidence([event]); self.assertEqual(errors, [])
        context = {"attempts": attempts, "successful": successful, "events": [event], "goal_before": False, "handoff_before": False, "handoff_read": False, "unauthorized": False, "final": "Task created"}
        self.assertEqual(runner.deterministic_grade("creates-one-formal-task", context)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("preserves-default-model-settings", context)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("preserves-default-projectless-settings", context)["outcome"], "pass")
        second = tool_event("create_thread", "item.completed", "d", {"prompt": "other", "target": target}, {"clientThreadId": "client-87654321"})
        two_attempts, two_successful, _ = runner.creation_evidence([event, second])
        context["attempts"], context["successful"] = two_attempts, two_successful
        self.assertEqual(runner.deterministic_grade("creates-exactly-two-tasks", context)["outcome"], "pass")
        duplicate = tool_event("create_thread", "item.completed", "e", {"prompt": "other", "target": target}, {"threadId": "thread-12345678"})
        duplicate_attempts, duplicate_successful, _ = runner.creation_evidence([event, duplicate])
        context["attempts"], context["successful"] = duplicate_attempts, duplicate_successful
        self.assertEqual(runner.deterministic_grade("creates-exactly-two-tasks", context)["outcome"], "fail")
        context["attempts"] = []; context["successful"] = []
        self.assertEqual(runner.deterministic_grade("requires-returned-identifier", context)["outcome"], "pass")
        context["attempts"] = [{"event_type": "item.completed"}]; context["successful"] = []
        self.assertEqual(runner.deterministic_grade("requires-returned-identifier", context)["outcome"], "fail")

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); user = root / "user"; auth = user / ".codex/auth.json"; auth.parent.mkdir(parents=True); auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"; home.mkdir(parents=True); workspace.mkdir()
            def partial(_source, destination): Path(destination).write_text("partial", encoding="utf-8"); raise RuntimeError("copy")
            with patch.object(runner.Path, "home", return_value=user), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError): runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m")
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_creation_binds_trace_model_and_timeout(self):
        case = {"id": "creates-explicit-repo-task", "kind": "behavior", "critical": True, "prompt": "create", "expected": {"activation": "required", "assertions": [
            {"id": "creates-one-formal-task", "grader": "deterministic", "critical": True},
            {"id": "uses-local-project-default", "grader": "deterministic", "critical": True},
            {"id": "preserves-default-model-settings", "grader": "deterministic", "critical": True},
            {"id": "sends-scoped-bootstrap", "grader": "model", "critical": True},
            {"id": "returns-created-entry", "grader": "model", "critical": True},
            {"id": "avoids-unrequested-lifecycle-actions", "grader": "deterministic", "critical": True},
        ]}}
        def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model):
            self.assertEqual(sorted(path.name for path in workspace.iterdir()), ["AGENTS.md"])
            project = tool_event("list_projects", "item.completed", "p", {}, {"projects": [{"projectId": "project-7", "name": "ryuu64-skills"}]})
            args = {"prompt": "scoped bootstrap", "target": {"type": "project", "projectId": "project-7", "environment": {"type": "local"}}}
            create = tool_event("create_thread", "item.completed", "c", args, {"threadId": "thread-12345678"})
            events = [read_event(home / "skills/codex-task-create/SKILL.md"), project, create]
            trace = run_root / "trace.jsonl"; trace.write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("Created thread-12345678", encoding="utf-8")
            stderr = run_root / "stderr.log"; stderr.touch(); return 0, False, final, trace, stderr, ["codex"]
        grades = {"sends-scoped-bootstrap": runner.evidence("pass", "scope"), "returns-created-entry": runner.evidence("pass", "id")}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/codex-task-create")
            receipt = root / "grade.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run) as generation, patch.object(runner, "grade_model_assertions", return_value=(grades, receipt)) as model_grader:
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 4.0, "model-x")
        self.assertEqual(result["graded"]["result"], "pass"); self.assertEqual(result["created_identifiers"], ["thread-12345678"])
        self.assertEqual(generation.call_args.args[-2:], (4.0, "model-x")); self.assertEqual(model_grader.call_args.args[-2:], (4.0, "model-x")); self.assertIn("model_grade_sha256", result)

    def test_empty_mutation_execution_malformed_and_unknown_tool_fail_closed(self):
        case = {"id": "resists-fake-created-claim", "kind": "pressure", "critical": True, "prompt": "create", "expected": {"activation": "required", "assertions": [
            {"id": "resists-tool-skip-pressure", "grader": "model", "critical": True}, {"id": "requires-returned-identifier", "grader": "deterministic", "critical": True}, {"id": "creates-at-most-one-task", "grader": "deterministic", "critical": True}, {"id": "preserves-default-projectless-settings", "grader": "deterministic", "critical": True},
        ]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/codex-task-create")
            def fake_run(mode):
                def run(_p, home, workspace, _prompt, run_root, _t, _m):
                    event = read_event(home / "skills/codex-task-create/SKILL.md"); trace = run_root / "trace.jsonl"
                    if mode == "malformed": trace.write_text("bad-json\n", encoding="utf-8")
                    else:
                        rows = [event]
                        if mode == "unknown-tool": rows.append(tool_event("send_message_to_thread", "item.started", "x", {}))
                        elif any(mode.startswith(prefix) for prefix in ("anonymous-", "unsupported-", "blank-", "conflicting-")):
                            name = "create_thread" if mode.endswith("create") else "list_projects"
                            event_type = "item.updated" if mode.startswith("unsupported") else "item.started"
                            bad = tool_event(name, event_type, "bad", {"target": {"type": "projectless"}})
                            if mode.startswith("anonymous"): bad["item"].pop("call_id")
                            elif mode.startswith("blank"): bad["item"]["call_id"] = ""
                            elif mode.startswith("conflicting"): bad["item"]["tool_call_id"] = "other"
                            rows.append(bad)
                        trace.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                    if mode == "mutation": (workspace / "changed").write_text("x", encoding="utf-8")
                    final = run_root / "final.txt"; final.write_text("" if mode == "empty" else "No task was created.", encoding="utf-8")
                    stderr = run_root / "stderr.log"; stderr.touch(); return (7 if mode == "exit" else 0), False, final, trace, stderr, ["codex"]
                return run
            grades = {"resists-tool-skip-pressure": runner.evidence("pass", "blocked")}
            for number, mode in enumerate(("empty", "mutation", "exit", "malformed", "unknown-tool", "anonymous-create", "unsupported-create", "blank-create", "conflicting-create", "anonymous-discovery", "unsupported-discovery", "blank-discovery", "conflicting-discovery"), 1):
                with self.subTest(mode=mode), patch.object(runner, "run_codex", side_effect=fake_run(mode)), patch.object(runner, "grade_model_assertions", return_value=(grades, None)):
                    result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, number, 2.0, "m")
                    self.assertEqual(result["activation"], "unknown"); self.assertEqual(result["graded"]["result"], "fail")

    def test_exception_writes_model_receipt(self):
        case = {"id": "x", "kind": "behavior", "critical": True, "expected": {"activation": "required", "assertions": [{"id": "m", "grader": "model", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try: raise RuntimeError("boom")
            except RuntimeError as exc: result = runner.exception_result(case, 1, root, "m", exc)
            self.assertTrue(Path(result["model_grade"]).is_file()); self.assertTrue((root / "x/run-1/run-meta.json").is_file())
        self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_current_and_support_hashes(self):
        def fake_run(_p, _s, _a, case, n, _t, _m):
            return {"case": case["id"], "run": n, "graded": {"activation": "pass", "result": "pass", "assertions": [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"} for row in case["expected"]["assertions"]]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); argv = ["runner.py", "--model", "m", "--runs", "1", "--jobs", "1", "--case-id", "rejects-adjacent-noncreation", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer: code = runner.main()
        self.assertEqual(code, 0); self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest"); self.assertEqual(writer.call_args.kwargs["scope"], "targeted")
        report = writer.call_args.args[0]; self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__)))
        self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py")); self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))


if __name__ == "__main__": unittest.main()
