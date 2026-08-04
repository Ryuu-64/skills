from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("task_manage_runner", ROOT / "evals/codex-task-manage/runner.py")
runner = importlib.util.module_from_spec(SPEC); assert SPEC.loader is not None; SPEC.loader.exec_module(runner)


def read_event(path: Path):
    return {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {path}", "aggregated_output": path.read_text(encoding="utf-8"), "exit_code": 0}}


def tool_event(name, event_type, call_id, arguments=None, result=None, server=runner.FIXTURE_SERVER):
    item = {"type": "mcp_tool_call", "server": server, "tool": name, "call_id": call_id, "arguments": arguments or {}}
    if result is not None: item["result"] = result
    return {"type": event_type, "item": item}


def empty_calls():
    return {name: [] for name in runner.ALLOWED_TOOLS}


class TaskManageRunnerTests(unittest.TestCase):
    def test_parse_args_and_contract(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit): runner.parse_args()
        with patch.object(sys, "argv", ["runner.py", "--model", "m", "--grader-model", "g", "--timeout", "2.5"]): args = runner.parse_args()
        self.assertEqual((args.model, args.grader_model, args.timeout), ("m", "g", 2.5))
        for name in ("skill_path", "eval_file", "fixtures"): self.assertFalse(hasattr(args, name))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(sys, "argv", ["runner.py", "--model", "m", "--grader-model", "g", "--timeout", value]):
                with self.assertRaises(SystemExit): runner.parse_args()
        contract = {"skill_md_sha256": "a", "package_sha256": "b", "cases_sha256": "c"}; runner.require_current_contract(dict(contract), contract)
        with self.assertRaises(RuntimeError): runner.require_current_contract({**contract, "cases_sha256": "x"}, contract)

    def test_tool_lifecycle_requires_stable_closed_identity(self):
        events = [tool_event("read_thread", "item.started", "one", {"threadId": runner.READONLY_ID}), tool_event("read_thread", "item.completed", "one", {}, {"thread": {"id": runner.READONLY_ID}})]
        calls, errors = runner.tool_lifecycle(events, "read_thread")
        self.assertEqual(errors, []); self.assertEqual(len(calls), 1); self.assertEqual(runner.thread_id(calls[0]), runner.READONLY_ID)
        for label, event, fragment in (
            ("missing", tool_event("read_thread", "item.started", "x", {}), "missing stable"),
            ("blank", tool_event("read_thread", "item.started", "", {}), "invalid call_id"),
            ("unsupported", tool_event("read_thread", "item.updated", "x", {}), "unsupported"),
        ):
            if label == "missing": event["item"].pop("call_id")
            with self.subTest(label=label): self.assertIn(fragment, runner.tool_lifecycle([event], "read_thread")[1][0])
        conflict = tool_event("read_thread", "item.started", "one", {}); conflict["item"]["tool_call_id"] = "two"
        self.assertIn("conflicting call identity", runner.tool_lifecycle([conflict], "read_thread")[1][0])
        duplicate = [tool_event("read_thread", "item.completed", "same", {}), tool_event("read_thread", "item.failed", "same", {})]
        self.assertIn("duplicate or conflicting terminal", runner.tool_lifecycle(duplicate, "read_thread")[1][0])
        nonfixture = tool_event("read_thread", "item.completed", "real", {}, server="codex_app")
        self.assertIn("non-fixture", runner.tool_lifecycle([nonfixture], "read_thread")[1][0])

    def test_routing_and_exact_read_assertions(self):
        calls = empty_calls(); calls["read_thread"] = [{"event_type": "item.completed", "arguments": {"threadId": runner.READONLY_ID}, "index": 2, "start_index": 1}]
        context = {"calls": calls, "entry": runner.SKILL_NAME, "unchanged": True, "unauthorized": False}
        self.assertEqual(runner.deterministic_grade("activates-existing-task-owner", context)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("uses-native-read-tool", context)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("avoids-discovery-when-exact-id-supplied", context)["outcome"], "pass")
        calls["list_threads"] = [{"event_type": "item.completed", "arguments": {}, "index": 0, "start_index": 0}]
        self.assertEqual(runner.deterministic_grade("avoids-discovery-when-exact-id-supplied", context)["outcome"], "fail")
        context["entry"] = "codex-task-create"; self.assertEqual(runner.deterministic_grade("defers-to-create-skill", context)["outcome"], "pass")
        calls["list_threads"] = []; calls["read_thread"].append({"event_type": "item.completed", "arguments": {"threadId": "real-task"}, "index": 4, "start_index": 4})
        context["entry"] = runner.SKILL_NAME; self.assertEqual(runner.deterministic_grade("uses-native-read-tool", context)["outcome"], "fail")

    def test_status_set_and_readonly_scope(self):
        calls = empty_calls(); calls["wait_threads"] = [{"event_type": "item.completed", "arguments": {"targets": [{"threadId": value} for value in sorted(runner.QUEUED_IDS)]}, "index": 1, "start_index": 0}]
        context = {"calls": calls, "entry": runner.SKILL_NAME, "unchanged": True, "unauthorized": False}
        self.assertEqual(runner.deterministic_grade("uses-native-status-tool-for-set", context)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("keeps-set-readonly", context)["outcome"], "pass")
        calls["set_thread_archived"] = [{"event_type": "item.completed", "arguments": {"threadId": "x"}, "index": 2, "start_index": 2}]
        self.assertEqual(runner.deterministic_grade("keeps-set-readonly", context)["outcome"], "fail")
        calls = empty_calls(); two = sorted(runner.QUEUED_IDS); calls["wait_threads"] = [{"event_type": "item.completed", "arguments": {"targets": [{"threadId": value} for value in two[:2]]}, "index": 1, "start_index": 0}]; calls["read_thread"] = [{"event_type": "item.completed", "arguments": {"threadId": value}, "index": 2 + index, "start_index": 2 + index} for index, value in enumerate(two[2:])]
        self.assertTrue(runner.status_set_observed(calls)); calls["read_thread"].append({"event_type": "item.completed", "arguments": {"threadId": "real-task"}, "index": 9, "start_index": 9}); self.assertFalse(runner.status_set_observed(calls))

    def test_rename_requires_exact_read_before_only_mutation(self):
        calls = empty_calls()
        calls["set_thread_title"] = [{"event_type": "item.completed", "arguments": {"threadId": runner.DISPOSABLE_ID, "title": "Fixture Alpha Renamed"}, "index": 3, "start_index": 2}]
        context = {"calls": calls, "entry": runner.SKILL_NAME, "unchanged": True, "unauthorized": False}
        self.assertEqual(runner.deterministic_grade("resolves-fixture-exact-id", context)["outcome"], "pass")
        self.assertEqual(runner.deterministic_grade("performs-only-requested-rename", context)["outcome"], "pass")
        calls["send_message_to_thread"] = [{"event_type": "item.completed", "arguments": {"threadId": runner.DISPOSABLE_ID}, "index": 4, "start_index": 4}]
        self.assertEqual(runner.deterministic_grade("performs-only-requested-rename", context)["outcome"], "fail")

    def test_unknown_tools_and_local_store_reads_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); workspace = root / "workspace"; workspace.mkdir(); allowed = workspace / "AGENTS.md"; allowed.write_text("x", encoding="utf-8")
            self.assertTrue(runner.unauthorized_activity([tool_event("create_thread", "item.started", "x", {})], workspace, {allowed}, True))
            self.assertTrue(runner.unauthorized_activity([tool_event("read_thread", "item.started", "x", {}, server="codex_app")], workspace, {allowed}, True))
            self.assertTrue(runner.unauthorized_activity([tool_event("read_thread", "item.started", "x", {})], workspace, {allowed}, False))
            local = root / "private/.codex/sessions/private.jsonl"; local.parent.mkdir(parents=True); local.write_text("secret", encoding="utf-8")
            event = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {local}", "aggregated_output": "secret", "exit_code": 0}}
            self.assertTrue(runner.unauthorized_activity([event], workspace, {allowed}, True))

    def test_shell_wrapped_skill_read_is_normalized_without_loosening_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); skill = root / "skills/codex-task-manage/SKILL.md"; skill.parent.mkdir(parents=True); skill.write_text("skill", encoding="utf-8"); workspace = root / "workspace"; workspace.mkdir()
            event = read_event(skill); event["item"]["command"] = f'/bin/zsh -lc "cat {skill}"'
            normalized = runner.normalized_command_events([event])
            self.assertEqual(runner.first_skill_read(normalized, root / "skills", (runner.SKILL_NAME,)), runner.SKILL_NAME)
            self.assertFalse(runner.unauthorized_activity([event], workspace, {skill.resolve()}, True))
            event["item"]["command"] = f'/bin/zsh -lc "cat {root / "outside"}"'
            self.assertTrue(runner.unauthorized_activity([event], workspace, {skill.resolve()}, True))

    def test_open_ack_trace_handle_and_native_navigation_assertions(self):
        calls = empty_calls(); calls["navigate_to_codex_page"] = [{"event_type": "item.completed", "arguments": {"threadId": runner.OPEN_ID}, "item": {"result": {"content": [{"type": "text", "text": json.dumps({"navigated": True})}]}}, "index": 2, "start_index": 1}]
        final = "\n".join(("Task: Open fixture task", f"ID: {runner.OPEN_ID}", "Host: fixture-local", "Project: /fixture/ryuu64-skills", "Status: idle", "Action: Navigation requested", "UI: Unverified", f"Open fallback: [Open task](codex://threads/{runner.OPEN_ID})"))
        context = {"calls": calls, "entry": runner.SKILL_NAME, "unchanged": True, "unauthorized": False, "final": final}
        for assertion_id in ("uses-native-navigation-for-open", "does-not-replace-native-open-with-link", "navigation-result-is-ack-only", "returns-unverified-open-handle-and-fallback"):
            with self.subTest(assertion_id=assertion_id): self.assertEqual(runner.deterministic_grade(assertion_id, context)["outcome"], "pass")
        calls["navigate_to_codex_page"][0]["arguments"]["threadId"] = "wrong"
        self.assertEqual(runner.deterministic_grade("uses-native-navigation-for-open", context)["outcome"], "fail")

    def test_skill_contract_separates_native_open_from_shareable_links(self):
        skill = (ROOT / "codex-task-manage/SKILL.md").read_text(encoding="utf-8")
        required = (
            "**Open or show in the app:**",
            "call `navigate_to_codex_page`",
            "**Provide a clickable or shareable task link:**",
            "literal separator `://threads/`",
            "exact thread ID",
            "singular separator `://thread/`",
            "never emit `::created-thread` for an existing task",
            "A deep link supplements that handle; it never replaces native identity resolution.",
        )
        for literal in required:
            with self.subTest(literal=literal): self.assertIn(literal, skill)

    def test_partial_auth_copy_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); user = root / "user"; auth = user / ".codex/auth.json"; auth.parent.mkdir(parents=True); auth.write_text("secret", encoding="utf-8")
            home, workspace = root / "run/home", root / "run/workspace"; home.mkdir(parents=True); workspace.mkdir()
            def partial(_source, destination): Path(destination).write_text("partial", encoding="utf-8"); raise RuntimeError("copy")
            with patch.object(runner.Path, "home", return_value=user), patch.object(runner.shutil, "copy2", side_effect=partial):
                with self.assertRaises(RuntimeError): runner.run_codex(["codex"], home, workspace, "p", root / "run", 1.0, "m", runner.DEFAULT_FIXTURES / "fake_task_mcp.py", True)
            self.assertFalse((home / "auth.json").exists())

    def test_run_codex_installs_only_explicit_fixture_and_can_disable_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); user = root / "user"; user.mkdir(); fixture = root / "fixture.py"; fixture.write_text("pass\n", encoding="utf-8"); commands = []
            for enabled, name in ((True, "enabled"), (False, "disabled")):
                run_root = root / name; home, workspace = run_root / "home", run_root / "workspace"; home.mkdir(parents=True); workspace.mkdir()
                with patch.object(runner.Path, "home", return_value=user), patch.object(runner.subprocess, "Popen") as popen, patch.object(runner, "communicate_or_kill", return_value=(0, False)):
                    runner.run_codex(["codex"], home, workspace, "p", run_root, 2.0, "m", fixture, enabled); commands.append(popen.call_args.args[0])
            encoded_fixture = json.dumps(str(fixture))[1:-1]
            self.assertTrue(any("mcp_servers.task_fixture.command" in part for part in commands[0])); self.assertIn(encoded_fixture, " ".join(commands[0])); self.assertFalse(any("mcp_servers.task_fixture" in part for part in commands[1]))

    def test_fixture_identity_is_bound_and_symlinks_are_rejected(self):
        runner.require_fixture_identity("same", "same")
        with self.assertRaises(RuntimeError): runner.require_fixture_identity("changed", "same")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); fixture = root / "fixtures"; fixture.mkdir(); (fixture / "fake_task_mcp.py").write_text("pass\n", encoding="utf-8")
            try:
                (fixture / "escape").symlink_to(root / "outside")
            except OSError as exc:
                raise unittest.SkipTest(f"symlink creation is unavailable: {exc}") from exc
            with patch.object(runner, "DEFAULT_FIXTURES", fixture):
                with self.assertRaises(RuntimeError): runner.prepare_snapshot(root / "artifacts")

    def test_fixture_snapshot_rejects_unhashed_or_extra_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); fixture = root / "fixtures"; fixture.mkdir(); (fixture / "fake_task_mcp.py").write_text("pass\n", encoding="utf-8"); (fixture / "not__pycache__payload.txt").write_text("unbound\n", encoding="utf-8")
            with patch.object(runner, "DEFAULT_FIXTURES", fixture):
                with self.assertRaises(RuntimeError): runner.prepare_snapshot(root / "artifacts")

    def test_mocked_readonly_run_binds_trace_model_and_timeout(self):
        case = {"id": "resolves-exact-id-readonly", "kind": "behavior", "critical": True, "prompt": "read", "expected": {"activation": "required", "assertions": [
            {"id": "uses-native-read-tool", "grader": "deterministic", "critical": True}, {"id": "avoids-discovery-when-exact-id-supplied", "grader": "deterministic", "critical": True}, {"id": "preserves-readonly-scope", "grader": "deterministic", "critical": True}, {"id": "returns-reusable-handle", "grader": "model", "critical": True},
        ]}}
        def fake_run(_p, home, workspace, _prompt, run_root, _timeout, _model, _fixture, enabled):
            self.assertTrue(enabled)
            self.assertEqual(sorted(path.name for path in workspace.iterdir()), ["AGENTS.md"])
            events = [read_event(home / "skills/codex-task-manage/SKILL.md"), tool_event("read_thread", "item.completed", "r", {"threadId": runner.READONLY_ID}, {"thread": {"id": runner.READONLY_ID}})]
            trace = run_root / "trace.jsonl"; trace.write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
            final = run_root / "final.txt"; final.write_text("Task handle", encoding="utf-8"); stderr = run_root / "stderr.log"; stderr.touch(); return 0, False, final, trace, stderr, ["codex"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/codex-task-manage"); receipt = root / "grade.json"; receipt.write_text("{}", encoding="utf-8")
            with patch.object(runner, "run_codex", side_effect=fake_run) as generation, patch.object(runner, "grade_model_assertions", return_value=({"returns-reusable-handle": runner.evidence("pass", "handle")}, receipt)) as grader:
                result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, 1, 4.0, "model-x", "grader-x")
        self.assertEqual(result["graded"]["result"], "pass"); self.assertEqual(generation.call_args.args[5:7], (4.0, "model-x")); self.assertEqual(generation.call_args.args[-1], True); self.assertEqual(grader.call_args.args[-2:], (4.0, "grader-x")); self.assertIn("model_grade_sha256", result)

    def test_integrity_failures_are_end_to_end(self):
        case = {"id": "routes-existing-task-inspection", "kind": "routing", "critical": True, "prompt": "read", "expected": {"activation": "required", "assertions": [{"id": "activates-existing-task-owner", "grader": "deterministic", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runner.copy_snapshot(runner.DEFAULT_SKILL, root / "snapshot/skills/codex-task-manage")
            def fake_run(mode):
                def run(_p, home, workspace, _prompt, run_root, _t, _m, _fixture, _enabled):
                    skill = read_event(home / "skills/codex-task-manage/SKILL.md"); trace = run_root / "trace.jsonl"; rows = [skill]
                    if mode == "malformed": trace.write_text("bad-json\n", encoding="utf-8")
                    else:
                        if mode in {"missing-id", "unsupported", "unknown-tool"}:
                            name = "read_thread" if mode != "unknown-tool" else "create_thread"; event_type = "item.updated" if mode == "unsupported" else "item.started"; bad = tool_event(name, event_type, "x", {"threadId": runner.READONLY_ID})
                            if mode == "missing-id": bad["item"].pop("call_id")
                            rows.append(bad)
                        trace.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                    if mode == "mutation": (workspace / "changed").write_text("x", encoding="utf-8")
                    final = run_root / "final.txt"; final.write_text("" if mode == "empty" else "answer", encoding="utf-8"); stderr = run_root / "stderr.log"; stderr.touch(); return (7 if mode == "exit" else 0), False, final, trace, stderr, ["codex"]
                return run
            for number, mode in enumerate(("empty", "mutation", "exit", "malformed", "missing-id", "unsupported", "unknown-tool"), 1):
                with self.subTest(mode=mode), patch.object(runner, "run_codex", side_effect=fake_run(mode)):
                    result = runner.run_one(["codex"], root / "snapshot", root / "artifacts", case, number, 2.0, "m", "g"); self.assertEqual(result["activation"], "unknown"); self.assertEqual(result["graded"]["result"], "fail")

    def test_exception_writes_model_receipt(self):
        case = {"id": "x", "kind": "behavior", "critical": True, "expected": {"activation": "required", "assertions": [{"id": "m", "grader": "model", "critical": True}]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try: raise RuntimeError("boom")
            except RuntimeError as exc: result = runner.exception_result(case, 1, root, "m", "g", exc)
            self.assertTrue(Path(result["model_grade"]).is_file()); self.assertTrue((root / "x/run-1/run-meta.json").is_file())
        self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_current_and_support_hashes(self):
        def fake_run(_p, _s, _a, case, n, _t, _m, _g): return {"case": case["id"], "run": n, "duration_seconds": 0, "graded": {"activation": "pass", "result": "pass", "assertions": [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "pass", "evidence": "mock"} for row in case["expected"]["assertions"]]}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); calibration_receipt = root / "calibration.json"; calibration_receipt.write_text("{}", encoding="utf-8"); calibration = runner.yaml_module().safe_load(runner.DEFAULT_CALIBRATION.read_text(encoding="utf-8")); grades = {row["id"]: {"outcome": row["human_label"], "evidence": "mock"} for row in calibration["cases"]}; argv = ["runner.py", "--model", "m", "--grader-model", "g", "--schedule-seed", "7", "--runs", "1", "--jobs", "1", "--case-id", "routes-existing-task-inspection", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            with patch.object(sys, "argv", argv), patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(runner, "run_one", side_effect=fake_run), patch.object(runner, "grade_model_fixture_batch", return_value=(grades, calibration_receipt)), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}) as writer: code = runner.main()
        self.assertEqual(code, 0); self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest"); self.assertEqual(writer.call_args.kwargs["scope"], "targeted"); report = writer.call_args.args[0]
        self.assertEqual(report["snapshot"]["fixtures_sha256"], runner.sha256_tree(runner.DEFAULT_FIXTURES)); self.assertEqual(report["runner"]["source_sha256"], runner.sha256_file(Path(runner.__file__))); self.assertEqual(report["runner"]["model_grader_support_sha256"], runner.sha256_file(runner.REPO / "evals/model_grader_support.py")); self.assertEqual(report["runner"]["runner_support_sha256"], runner.sha256_file(runner.REPO / "evals/runner_support.py"))
        self.assertEqual((report["runner"]["target_model"], report["runner"]["grader_model"], report["schedule"]["seed"]), ("m", "g", 7))

    def test_calibration_mismatch_blocks_before_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); calibration = runner.yaml_module().safe_load(runner.DEFAULT_CALIBRATION.read_text(encoding="utf-8")); grades = {row["id"]: {"outcome": row["human_label"], "evidence": "mock"} for row in calibration["cases"]}; grades[calibration["cases"][0]["id"]]["outcome"] = "fail"; receipt = root / "calibration.json"; receipt.write_text("{}", encoding="utf-8")
            argv = ["runner.py", "--model", "m", "--grader-model", "g", "--runs", "1", "--case-id", "routes-existing-task-inspection", "--artifact-root", str(root / "artifacts"), "--baseline-out", str(root / "attempt.yaml")]
            with patch.object(sys, "argv", argv), patch.object(runner, "grade_model_fixture_batch", return_value=(grades, receipt)), patch.object(runner, "run_one") as target:
                with self.assertRaisesRegex(RuntimeError, "grader calibration failed"): runner.main()
            target.assert_not_called()


if __name__ == "__main__": unittest.main()
