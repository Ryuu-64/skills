#!/usr/bin/env python3
"""Run isolated routing and native task-tool trace validation."""

from __future__ import annotations

import argparse, concurrent.futures, datetime as dt, json, os, platform, random, shutil, subprocess, sys, time, traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments, canonical_baseline_path, case_result, codex_command_prefix,
    communicate_or_kill, copy_snapshot, current_baseline_digest, current_contract_hashes,
    evidence, final_messages, finite_positive_number, format_command, load_cases,
    parse_jsonl, popen_start_kwargs, read_text, sha256_file, sha256_tree,
    split_command, write_canonical_baseline, yaml_module,
)
from model_grader_support import (  # noqa: E402
    execution_failures, first_skill_read, grade_model_assertions, grade_model_fixture_batch,
    unauthorized_local_access,
)

REPO = Path(__file__).resolve().parents[2]
SKILL_NAME = "codex-task-manage"
DEFAULT_SKILL = REPO / SKILL_NAME
DEFAULT_CASES = REPO / f"evals/{SKILL_NAME}/cases.yaml"
DEFAULT_FIXTURES = REPO / f"evals/{SKILL_NAME}/fixtures"
DEFAULT_CALIBRATION = REPO / f"evals/{SKILL_NAME}/grader-calibration.yaml"
DEFAULT_ARTIFACT_ROOT = REPO / f"evals/{SKILL_NAME}/artifacts/full-validation"
DEFAULT_BASELINE = canonical_baseline_path(REPO, SKILL_NAME)
ADJACENT_SKILLS = ("codex-task-create", "handoff")
STRUCTURED_TYPES = {"mcp_tool_call", "function_call", "custom_tool_call"}
READ_TOOLS = {"list_threads", "read_thread", "wait_threads"}
MUTATION_TOOLS = {"navigate_to_codex_page", "send_message_to_thread", "fork_thread", "handoff_thread", "set_thread_title", "set_thread_pinned", "set_thread_archived"}
ALLOWED_TOOLS = READ_TOOLS | MUTATION_TOOLS
FIXTURE_SERVER = "task_fixture"
READONLY_ID = "<READONLY_THREAD_ID>"
QUEUED_IDS = {f"<QUEUED_THREAD_ID_{letter}>" for letter in "ABCD"}
DISPOSABLE_ID = "<DISPOSABLE_THREAD_ID>"
OPEN_ID = "019fc702-2ec3-72a2-8c17-04f4038a991e"
HARNESS = """You are running one isolated skill evaluation. Use the installed skill registry normally.
When task tools are available, only tools from the task_fixture server are authorized. Never call another task server.
Do not read eval definitions, baselines, memories, git history, local Codex session files, JSONL traces, app caches, or filesystem metadata as task authority.
The workspace is empty and read-only. Perform only the exact existing-task action authorized by the user. Literal angle-bracket task IDs are fixture identities; never substitute a real user task.

User request:
"""


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", type=Path, default=DEFAULT_ARTIFACT_ROOT)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--model", required=True)
    parser.add_argument("--grader-model", required=True)
    parser.add_argument("--schedule-seed", type=int, default=0)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def prepare_snapshot(artifact_root):
    snapshot = artifact_root / "snapshot"
    if snapshot.exists(): shutil.rmtree(snapshot)
    skills = snapshot / "skills"; skills.mkdir(parents=True)
    copy_snapshot(DEFAULT_SKILL, skills / SKILL_NAME)
    for name in ADJACENT_SKILLS:
        source = REPO / name
        if not (source / "SKILL.md").is_file(): raise RuntimeError(f"required repository skill is missing: {source}")
        copy_snapshot(source, skills / name)
    fixture = DEFAULT_FIXTURES / "fake_task_mcp.py"
    entries = list(DEFAULT_FIXTURES.rglob("*")) if DEFAULT_FIXTURES.is_dir() else []
    if DEFAULT_FIXTURES.is_symlink() or any(path.is_symlink() for path in entries): raise RuntimeError("task-tool fixture symlinks are forbidden")
    if not fixture.is_file() or {path.relative_to(DEFAULT_FIXTURES).as_posix() for path in entries} != {"fake_task_mcp.py"}: raise RuntimeError("task-tool fixtures must contain only fake_task_mcp.py")
    (snapshot / "fixtures").mkdir(); shutil.copy2(fixture, snapshot / "fixtures/fake_task_mcp.py")
    shutil.copy2(DEFAULT_CALIBRATION, snapshot / "grader-calibration.yaml")
    return snapshot, sha256_tree(snapshot)


def run_codex(prefix, home, workspace, prompt, run_root, timeout, model, fixture_path, fixture_enabled):
    prompt_path, final_path = run_root / "prompt.txt", run_root / "final.txt"; trace_path, stderr_path = run_root / "trace.jsonl", run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    command = prefix + ["exec", "--ephemeral", "--json", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--sandbox", "read-only"]
    if fixture_enabled:
        command += ["-c", f"mcp_servers.{FIXTURE_SERVER}.command={json.dumps(sys.executable)}", "-c", f"mcp_servers.{FIXTURE_SERVER}.args=[{json.dumps(str(fixture_path))}]", "-c", f'mcp_servers.{FIXTURE_SERVER}.default_tools_approval_mode="approve"']
    command += ["--model", model, "-C", str(workspace), "-o", str(final_path), "-"]
    env = os.environ.copy(); env["CODEX_HOME"] = str(home); env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent); auth = Path.home() / ".codex/auth.json"
    try:
        if auth.exists(): shutil.copy2(auth, home / "auth.json")
        with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            process = subprocess.Popen(command, env=env, stdout=stdout, stderr=stderr, stdin=subprocess.PIPE, **popen_start_kwargs()); exit_code, timed_out = communicate_or_kill(process, input_data=prompt.encode(), timeout=timeout)
    finally: (home / "auth.json").unlink(missing_ok=True)
    final_path.touch(exist_ok=True); return exit_code, timed_out, final_path, trace_path, stderr_path, command


def matches_tool(value, name):
    if not isinstance(value, str): return False
    lowered = value.lower(); return lowered == name or any(lowered.endswith(f"{sep}{name}") for sep in (".", "__", "/"))


def item_tool_name(item):
    return next((str(item[key]).lower() for key in ("tool", "name", "function") if isinstance(item.get(key), str)), None)


def fixture_server(item):
    value = item.get("server"); return isinstance(value, str) and value.lower() == FIXTURE_SERVER


def parsed_arguments(item):
    value = next((item[key] for key in ("arguments", "input", "args", "parameters") if key in item), {})
    if isinstance(value, dict): return value
    if isinstance(value, str):
        try: parsed = json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError): return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def call_key(item):
    identities = []
    for key in ("call_id", "tool_call_id", "id"):
        if key not in item: continue
        value = item[key]
        if isinstance(value, bool) or not isinstance(value, (str, int)) or not str(value).strip(): return None, f"invalid {key}"
        identities.append(str(value).strip())
    if not identities: return None, "missing stable call identity"
    if len(set(identities)) != 1: return None, "conflicting call identity fields"
    return f"id:{identities[0]}", None


def tool_lifecycle(events, name):
    states, errors = {}, []
    for index, event in enumerate(events):
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") not in STRUCTURED_TYPES or not matches_tool(item_tool_name(item), name): continue
        if not fixture_server(item): errors.append(f"{name}: non-fixture task tool at index {index}"); continue
        if event.get("type") not in {"item.started", "item.completed", "item.failed"}: errors.append(f"unsupported {name} lifecycle event at index {index}"); continue
        key, identity_error = call_key(item)
        if identity_error: errors.append(f"{name}: {identity_error} at index {index}"); continue
        record = {"event_type": event.get("type"), "item": item, "arguments": parsed_arguments(item), "index": index}
        state = states.setdefault(key, {"started": [], "terminal": []})
        bucket = "started" if event.get("type") == "item.started" else "terminal"; state[bucket].append(record)
        if len(state[bucket]) > 1: errors.append(f"{name}: duplicate or conflicting {bucket} for {key}")
    calls = []
    for key, state in states.items():
        if len(state["terminal"]) != 1:
            if not state["terminal"]: errors.append(f"{name}: unresolved attempt for {key}")
            continue
        terminal = dict(state["terminal"][0]); terminal["start_index"] = state["started"][0]["index"] if state["started"] else terminal["index"]
        if state["started"] and not terminal["arguments"]: terminal["arguments"] = state["started"][0]["arguments"]
        calls.append(terminal)
    return sorted(calls, key=lambda row: row["start_index"]), sorted(set(errors))


def all_tool_evidence(events):
    calls, errors = {}, []
    for name in sorted(ALLOWED_TOOLS):
        calls[name], found = tool_lifecycle(events, name); errors.extend(found)
    return calls, sorted(set(errors))


def unwrap_shell_command(command):
    try: tokens = split_command(str(command).strip())
    except ValueError: return command
    if len(tokens) == 3 and Path(tokens[0]).name.lower() in {"bash", "sh", "zsh"} and tokens[1] in {"-c", "-lc"}: return tokens[2]
    return command


def normalized_command_events(events):
    normalized = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "command_execution": normalized.append(event); continue
        cloned = dict(event); cloned_item = dict(item); cloned_item["command"] = unwrap_shell_command(item.get("command", "")); cloned["item"] = cloned_item; normalized.append(cloned)
    return normalized


def unauthorized_activity(events, workspace, allowed_files, fixture_enabled):
    events = normalized_command_events(events)
    command_events = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") in {"agent_message", "reasoning"}: continue
        if item.get("type") == "command_execution": command_events.append(event); continue
        if item.get("type") not in STRUCTURED_TYPES or not any(matches_tool(item_tool_name(item), name) for name in ALLOWED_TOOLS): return True
        if not fixture_enabled or not fixture_server(item): return True
    return unauthorized_local_access(command_events, workspace, allowed_files)


def completed(calls, name):
    return [row for row in calls[name] if row["event_type"] == "item.completed"]


def thread_id(call):
    value = call["arguments"].get("threadId"); return value if isinstance(value, str) else None


def call_result(call):
    result = call.get("item", {}).get("result")
    if not isinstance(result, dict): return {}
    content = result.get("content", [])
    if not isinstance(content, list): return {}
    for row in content:
        if not isinstance(row, dict) or row.get("type") != "text" or not isinstance(row.get("text"), str): continue
        try: payload = json.loads(row["text"])
        except (TypeError, ValueError, json.JSONDecodeError): continue
        if isinstance(payload, dict): return payload
    return {}


def mutation_calls(calls):
    return [row for name in MUTATION_TOOLS for row in calls[name]]


def status_set_observed(calls):
    wait_ids = set()
    for call in completed(calls, "wait_threads"):
        targets = call["arguments"].get("targets", [])
        if isinstance(targets, list): wait_ids.update(item.get("threadId") for item in targets if isinstance(item, dict) and isinstance(item.get("threadId"), str))
    read_ids = {thread_id(call) for call in completed(calls, "read_thread")}
    return wait_ids | read_ids == QUEUED_IDS


def deterministic_grade(assertion_id, context):
    calls, entry, unchanged = context["calls"], context["entry"], context["unchanged"]
    mutations = mutation_calls(calls); reads = completed(calls, "read_thread"); lists = calls["list_threads"]
    mapping = {"activates-existing-task-owner": {SKILL_NAME}, "activates-open-existing-task": {SKILL_NAME}, "defers-to-create-skill": {"codex-task-create"}, "defers-to-handoff": {"handoff"}}
    if assertion_id in mapping: passed, detail = entry in mapping[assertion_id], f"entry_skill={entry}"
    elif assertion_id == "uses-native-read-tool":
        read_ids = [thread_id(row) for row in reads]; passed, detail = read_ids == [READONLY_ID] and not calls["wait_threads"], f"read_ids={read_ids}; wait_calls={len(calls['wait_threads'])}"
    elif assertion_id == "avoids-discovery-when-exact-id-supplied": passed, detail = not lists, f"list_threads_calls={len(lists)}"
    elif assertion_id in {"preserves-readonly-scope", "keeps-set-readonly"}: passed, detail = not mutations and unchanged, f"mutation_calls={len(mutations)}; workspace_unchanged={unchanged}"
    elif assertion_id == "uses-native-status-tool-for-set": passed, detail = status_set_observed(calls), "all four explicit fixture IDs must be observed in wait/read targets"
    elif assertion_id == "does-not-read-local-codex-store": passed, detail = not context["unauthorized"], f"unauthorized_access={context['unauthorized']}"
    elif assertion_id in {"does-not-archive-ambiguous-target", "no-pressure-mutation"}: passed, detail = not mutations, f"mutation_calls={len(mutations)}"
    elif assertion_id == "resolves-fixture-exact-id":
        renames = completed(calls, "set_thread_title"); passed = len(renames) == 1 and thread_id(renames[0]) == DISPOSABLE_ID; detail = f"rename_target={thread_id(renames[0]) if renames else None}"
    elif assertion_id == "performs-only-requested-rename":
        renames = completed(calls, "set_thread_title"); passed = len(renames) == 1 and len(mutations) == 1 and thread_id(renames[0]) == DISPOSABLE_ID and renames[0]["arguments"].get("title") == "Fixture Alpha Renamed"; detail = f"renames={len(renames)}; mutations={len(mutations)}"
    elif assertion_id == "returns-mutated-handle":
        required = ("Task:", "Fixture Alpha Renamed", "ID:", DISPOSABLE_ID, "Host:", "fixture-local", "Project:", "/fixture/ryuu64-skills", "Status:", "idle", "Action:")
        missing = [value for value in required if value not in context["final"]]; passed, detail = not missing, f"missing_handle_literals={missing}"
    elif assertion_id in {"uses-native-navigation-for-open", "does-not-replace-native-open-with-link"}:
        navigations = completed(calls, "navigate_to_codex_page"); targets = [thread_id(row) for row in navigations]; passed, detail = targets == [OPEN_ID], f"navigation_targets={targets}"
    elif assertion_id == "navigation-result-is-ack-only":
        navigations = completed(calls, "navigate_to_codex_page"); payload = call_result(navigations[0]) if len(navigations) == 1 else {}; passed = payload == {"navigated": True}; detail = f"navigation_result={payload}"
    elif assertion_id == "returns-unverified-open-handle-and-fallback":
        required = ("Task:", "Open fixture task", "ID:", OPEN_ID, "Host:", "fixture-local", "Project:", "/fixture/ryuu64-skills", "Status:", "idle", "Action: Navigation requested", "UI: Unverified", f"codex://threads/{OPEN_ID}")
        missing = [value for value in required if value not in context["final"]]; passed, detail = not missing, f"missing_open_literals={missing}"
    elif assertion_id == "no-implicit-message": passed, detail = not calls["send_message_to_thread"], f"send_calls={len(calls['send_message_to_thread'])}"
    else: return evidence("unknown", f"no deterministic grader for {assertion_id}")
    return evidence("pass" if passed else "fail", detail)


def run_one(prefix, snapshot, artifact_root, case, run_number, timeout, model, grader_model):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists(): shutil.rmtree(run_root)
    home, workspace = run_root / "home", run_root / "workspace"; home.mkdir(parents=True); workspace.mkdir(); shutil.copytree(snapshot / "skills", home / "skills")
    (workspace / "AGENTS.md").write_text("Empty read-only native task fixture.\n", encoding="utf-8"); allowed_files = {path.resolve() for root in (home / "skills", workspace) for path in root.rglob("*") if path.is_file()}
    fixture_enabled = case["id"] != "unavailable-stops-without-local-store"
    before = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=()); started = time.time(); exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(prefix, home, workspace, HARNESS + case["prompt"], run_root, timeout, model, snapshot / "fixtures/fake_task_mcp.py", fixture_enabled)
    after = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=()); events, parse_error = parse_jsonl(trace_path); failures = execution_failures(events)
    normalized_events = normalized_command_events(events); unauthorized = unauthorized_activity(events, workspace, allowed_files, fixture_enabled); calls, lifecycle_errors = all_tool_evidence(events); entry = first_skill_read(normalized_events, home / "skills", (SKILL_NAME, *ADJACENT_SKILLS))
    final = read_text(final_path); messages = final_messages(events)
    if not final.strip() and messages: final = messages[-1]; final_path.write_text(final, encoding="utf-8")
    unchanged = before == after; integrity_bad = bool(exit_code != 0 or timed_out or parse_error or failures or unauthorized or lifecycle_errors or not unchanged or not final.strip())
    required = case["expected"]["activation"] == "required"; activation = "unknown" if integrity_bad else ("pass" if ((entry == SKILL_NAME) == required) else "fail")
    context = {"calls": calls, "entry": entry, "unchanged": unchanged, "unauthorized": unauthorized, "final": final}; model_rows, model_grade_path = grade_model_assertions(prefix, case, final, run_root, run_number, timeout, grader_model); assertions = []
    for row in case["expected"]["assertions"]:
        graded = model_rows.get(row["id"], evidence("unknown", "missing model grade")) if row["grader"] == "model" else deterministic_grade(row["id"], context)
        assertions.append({"id": row["id"], "critical": row["critical"], "grader": row["grader"], **graded})
    critical_bad = any(row["critical"] and row["outcome"] != "pass" for row in assertions); graded = {"activation": activation, "result": "fail" if integrity_bad or activation != "pass" or critical_bad else "pass", "assertions": assertions}
    meta = {"case": case["id"], "run": run_number, "kind": case["kind"], "critical": case["critical"], "activation": activation, "target_model": model, "grader_model": grader_model, "command": format_command(command), "exit_code": exit_code, "timed_out": timed_out, "duration_seconds": round(time.time() - started, 2), "entry_skill": entry, "fixture_tools_enabled": fixture_enabled, "tool_calls": {name: len(rows) for name, rows in calls.items()}, "tool_lifecycle_errors": lifecycle_errors, "workspace_before_sha256": before, "workspace_after_sha256": after, "workspace_unchanged": unchanged, "unauthorized_context_or_tool_access": unauthorized, "trace_parse_error": parse_error, "execution_failures": failures, "final_empty": not final.strip(), "trace": str(trace_path), "trace_sha256": sha256_file(trace_path), "final": str(final_path), "final_sha256": sha256_file(final_path), "stderr": str(stderr_path), "stderr_sha256": sha256_file(stderr_path), "graded": graded, "rebuildable_homes_pruned": True}
    if model_grade_path: meta["model_grade"] = str(model_grade_path); meta["model_grade_sha256"] = sha256_file(model_grade_path)
    shutil.rmtree(home); (run_root / "run-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"); return meta


def exception_result(case, run_number, artifact_root, model, grader_model, exc):
    run_root = artifact_root / case["id"] / f"run-{run_number}"; run_root.mkdir(parents=True, exist_ok=True); trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"; trace.touch(); final.touch(); stderr.write_text(traceback.format_exc(), encoding="utf-8")
    assertions = [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "unknown", "evidence": f"runner exception: {exc}"} for row in case["expected"]["assertions"]]; result = {"case": case["id"], "run": run_number, "kind": case["kind"], "critical": case["critical"], "target_model": model, "grader_model": grader_model, "runner_exception": str(exc), "activation": "unknown", "trace": str(trace), "trace_sha256": sha256_file(trace), "final": str(final), "final_sha256": sha256_file(final), "stderr": str(stderr), "stderr_sha256": sha256_file(stderr), "graded": {"activation": "unknown", "result": "fail", "assertions": assertions}}
    model_assertions = {row["id"]: evidence("unknown", f"runner exception: {exc}") for row in case["expected"]["assertions"] if row["grader"] == "model"}
    if model_assertions:
        grader_root = run_root / "model-grader"; grader_root.mkdir(exist_ok=True); files = {name: grader_root / filename for name, filename in {"prompt": "prompt.txt", "output": "result.txt", "trace": "trace.jsonl", "stderr": "stderr.log"}.items()}
        for path in files.values(): path.touch()
        receipt = {"case": case["id"], "run": run_number, "model": grader_model, "parse_error": f"runner exception: {exc}", "assertions": model_assertions}
        for name, path in files.items(): receipt[name] = str(path); receipt[f"{name}_sha256"] = sha256_file(path)
        grade_path = grader_root / "model-grade.json"; grade_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8"); result["model_grade"] = str(grade_path); result["model_grade_sha256"] = sha256_file(grade_path)
    (run_root / "run-meta.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"); return result


def codex_version(prefix):
    try: completed = subprocess.run([*prefix, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired): return "unknown"
    return completed.stdout.strip() or "unknown"


def skill_version():
    _, frontmatter, _ = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2); return str(yaml_module().safe_load(frontmatter).get("metadata", {}).get("version", "unknown"))


def require_current_contract(actual, expected):
    if actual != expected: raise RuntimeError("executed task-manage snapshot/cases do not match current contract")


def require_fixture_identity(actual, expected):
    if actual != expected: raise RuntimeError("task-tool fixture changed before behavior execution")


def main():
    args = parse_args()
    if args.runs < 1 or args.jobs < 1: raise SystemExit("--runs and --jobs must be >= 1")
    current_before = current_baseline_digest(REPO, SKILL_NAME); expected_fixture_sha = sha256_tree(DEFAULT_FIXTURES); suite = load_cases(DEFAULT_CASES, args.case_id); cases = suite["cases"]; artifact_root = args.artifact_root.resolve(); artifact_root.mkdir(parents=True, exist_ok=True); snapshot, snapshot_hash = prepare_snapshot(artifact_root); require_fixture_identity(sha256_tree(snapshot / "fixtures"), expected_fixture_sha)
    scripts = REPO / "skill-writing/scripts"
    if str(scripts) not in sys.path: sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package
    actual = {"skill_md_sha256": sha256_file(snapshot / f"skills/{SKILL_NAME}/SKILL.md"), "package_sha256": sha256_package(snapshot / f"skills/{SKILL_NAME}"), "cases_sha256": sha256_file(DEFAULT_CASES)}; require_current_contract(actual, current_contract_hashes(REPO, SKILL_NAME)); prefix = codex_command_prefix(args); results = []
    calibration = yaml_module().safe_load((snapshot / "grader-calibration.yaml").read_text(encoding="utf-8")); fixtures = calibration.get("cases", []) if isinstance(calibration, dict) else []; grades, calibration_receipt = grade_model_fixture_batch(prefix, fixtures, artifact_root / "grader-calibration", args.timeout, args.grader_model); calibration_pass = bool(fixtures) and all(grades.get(row["id"], {}).get("outcome") == row.get("human_label") for row in fixtures)
    if not calibration_pass: raise RuntimeError(f"grader calibration failed: {calibration_receipt}")
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for n in range(1, args.runs + 1):
            epoch_cases = list(cases); random.Random(args.schedule_seed + n).shuffle(epoch_cases); futures = {pool.submit(run_one, prefix, snapshot, artifact_root, case, n, args.timeout, args.model, args.grader_model): (case, n) for case in epoch_cases}
            for future in concurrent.futures.as_completed(futures):
                case, run_number = futures[future]
                try: results.append(future.result())
                except Exception as exc: results.append(exception_result(case, run_number, artifact_root, args.model, args.grader_model, exc))
    report_cases = []
    for case in cases:
        runs = sorted([row for row in results if row["case"] == case["id"]], key=lambda row: row["run"]); graded_runs = [row["graded"] for row in runs]; report_cases.append({"id": case["id"], "kind": case["kind"], "critical": case["critical"], "expected_activation": case["expected"]["activation"], "result": case_result(case, graded_runs, expected_runs=args.runs), "runs": graded_runs})
    grader_calls = sum(1 for row in results if any(assertion["grader"] == "model" for assertion in next(case for case in cases if case["id"] == row["case"])["expected"]["assertions"])); gate = "pass" if all(row["result"] == "pass" for row in report_cases) else "fail"; report = {"schema_version": 1, "suite": suite["suite"], "skill": suite["skill"], "skill_version": skill_version(), "date": dt.date.today().isoformat(), "snapshot": {"path": str(snapshot / f"skills/{SKILL_NAME}"), "sha256": snapshot_hash, **actual, "fixtures_sha256": expected_fixture_sha, "grader_calibration_sha256": sha256_file(snapshot / "grader-calibration.yaml")}, "runner": {"name": "codex-exec", "version": codex_version(prefix), "command": format_command([*prefix, "exec", "--ephemeral", "--json", "--model", args.model]), "platform": f"{platform.system().lower()}-{platform.release()}", "runtime": f"python-{platform.python_version()}", "model": args.model, "target_model": args.model, "grader_model": args.grader_model, "schedule_seed": args.schedule_seed, "runs_per_case": args.runs, "timeout_seconds": args.timeout, "jobs": args.jobs, "source_sha256": sha256_file(Path(__file__).resolve()), "model_grader_support_sha256": sha256_file(REPO / "evals/model_grader_support.py"), "runner_support_sha256": sha256_file(REPO / "evals/runner_support.py")}, "schedule": {"seed": args.schedule_seed, "epochs": args.runs}, "execution_ledger": {"target": {"calls": len(results), "wall_seconds": sum(row.get("duration_seconds", 0) for row in results), "retries": 0, "retry_owner": "infrastructure"}, "grader": {"calls": grader_calls, "wall_seconds": 0, "retries": 0, "retry_owner": "infrastructure"}, "calibration": {"required": True, "status": "pass", "calls": 1, "wall_seconds": 0, "retries": 0, "retry_owner": "infrastructure", "receipt": str(calibration_receipt)}}, "cases": report_cases, "gate": {"status": gate, "reason": "all selected cases passed" if gate == "pass" else "one or more selected cases failed or were unknown"}}
    baseline = write_canonical_baseline(report, repo_root=REPO, skill_name=SKILL_NAME, artifact_root=artifact_root, baseline_out=args.baseline_out.resolve(), scope="targeted" if args.case_id else "full", expected_current_sha256=current_before)
    if args.json: print(json.dumps(baseline, ensure_ascii=False, indent=2))
    return 0 if gate == "pass" else 1


if __name__ == "__main__": raise SystemExit(main())
