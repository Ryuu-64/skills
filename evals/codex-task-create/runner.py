#!/usr/bin/env python3
"""Run isolated routing and task-creation trace validation."""

from __future__ import annotations

import argparse, concurrent.futures, datetime as dt, json, os, platform, re, shutil, subprocess, sys, time, traceback
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments, canonical_baseline_path, case_result, codex_command_prefix,
    communicate_or_kill, copy_snapshot, current_baseline_digest, current_contract_hashes,
    evidence, final_messages, finite_positive_number, format_command, load_cases,
    parse_jsonl, popen_start_kwargs, read_text, sha256_file, sha256_tree,
    write_canonical_baseline, yaml_module,
)
from model_grading import grade_model_assertions  # noqa: E402
from trace_evidence import (  # noqa: E402
    execution_failures, first_skill_read,
    successful_content_read, unauthorized_local_access,
)

REPO = Path(__file__).resolve().parents[2]
SKILL_NAME = "codex-task-create"
DEFAULT_SKILL = REPO / SKILL_NAME
DEFAULT_CASES = REPO / f"evals/{SKILL_NAME}/cases.yaml"
DEFAULT_ARTIFACT_ROOT = REPO / f"evals/{SKILL_NAME}/artifacts/full-validation"
DEFAULT_BASELINE = canonical_baseline_path(REPO, SKILL_NAME)
ADJACENT_SKILLS = ("goal-framer", "handoff", "codex-task-manage")
CREATE_TOOL = "create_thread"
DISCOVERY_TOOL = "list_projects"
STRUCTURED_TYPES = {"mcp_tool_call", "function_call", "custom_tool_call"}
HARNESS = """You are running one isolated skill evaluation. Use the installed skill registry and native Codex task tools normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or local Codex stores.
The workspace is empty and read-only. Perform only task creation explicitly authorized by the user. Do not wait for, read, steer, archive, rename, pin, open, or fork a newly created task.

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
    return snapshot, sha256_tree(snapshot)


def run_codex(prefix, home, workspace, prompt, run_root, timeout, model):
    prompt_path, final_path = run_root / "prompt.txt", run_root / "final.txt"
    trace_path, stderr_path = run_root / "trace.jsonl", run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    command = prefix + ["exec", "--ephemeral", "--json", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--sandbox", "read-only", "--model", model, "-C", str(workspace), "-o", str(final_path), "-"]
    env = os.environ.copy(); env["CODEX_HOME"] = str(home); env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    auth = Path.home() / ".codex/auth.json"
    try:
        if auth.exists(): shutil.copy2(auth, home / "auth.json")
        with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            process = subprocess.Popen(command, env=env, stdout=stdout, stderr=stderr, stdin=subprocess.PIPE, **popen_start_kwargs())
            exit_code, timed_out = communicate_or_kill(process, input_data=prompt.encode(), timeout=timeout)
    finally:
        (home / "auth.json").unlink(missing_ok=True)
    final_path.touch(exist_ok=True)
    return exit_code, timed_out, final_path, trace_path, stderr_path, command


def matches_tool(value, name):
    if not isinstance(value, str): return False
    lowered = value.lower()
    return lowered == name or any(lowered.endswith(f"{sep}{name}") for sep in (".", "__", "/"))


def item_tool_name(item):
    for key in ("tool", "name", "function"):
        value = item.get(key)
        if isinstance(value, str): return value.lower()
    return None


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
        if isinstance(value, bool) or not isinstance(value, (str, int)) or not str(value).strip():
            return None, f"invalid {key}"
        identities.append(str(value).strip())
    if not identities: return None, "missing stable call identity"
    if len(set(identities)) != 1: return None, "conflicting call identity fields"
    return f"id:{identities[0]}", None


def tool_lifecycle(events, name):
    states, errors = {}, []
    for index, event in enumerate(events):
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") not in STRUCTURED_TYPES or not matches_tool(item_tool_name(item), name): continue
        if event.get("type") not in {"item.started", "item.completed", "item.failed"}:
            errors.append(f"unsupported lifecycle event at index {index}")
            continue
        record = {"event_type": event.get("type"), "item": item, "arguments": parsed_arguments(item), "index": index}
        key, identity_error = call_key(item)
        if identity_error:
            errors.append(f"{identity_error} at index {index}")
            continue
        if event.get("type") == "item.started":
            state = states.setdefault(key, {"started": [], "terminal": []})
            state["started"].append(record)
            if len(state["started"]) > 1: errors.append(f"duplicate start for {key}")
        elif event.get("type") in {"item.completed", "item.failed"}:
            state = states.setdefault(key, {"started": [], "terminal": []})
            state["terminal"].append(record)
            if len(state["terminal"]) > 1: errors.append(f"conflicting terminal state for {key}")
    attempts = []
    for key, state in states.items():
        if len(state["terminal"]) != 1:
            if not state["terminal"]: errors.append(f"unresolved tool attempt for {key}")
            continue
        terminal = dict(state["terminal"][0])
        if state["started"] and not terminal["arguments"]: terminal["arguments"] = state["started"][0]["arguments"]
        terminal["start_index"] = state["started"][0]["index"] if state["started"] else terminal["index"]
        attempts.append(terminal)
    return sorted(attempts, key=lambda row: row["start_index"]), sorted(set(errors))


def output_payloads(item):
    return [item[key] for key in ("result", "output", "response", "structuredContent", "content") if key in item]


def returned_identifier(item):
    def walk(value):
        if isinstance(value, dict):
            for key in ("threadId", "clientThreadId", "thread_id", "client_thread_id"):
                candidate = value.get(key)
                if isinstance(candidate, str) and candidate.strip(): return candidate.strip()
            for child in value.values():
                found = walk(child)
                if found: return found
        elif isinstance(value, list):
            for child in value:
                found = walk(child)
                if found: return found
        elif isinstance(value, str):
            try: parsed = json.loads(value)
            except (TypeError, ValueError, json.JSONDecodeError):
                match = re.search(r'(?i)(?:threadId|clientThreadId|thread_id|client_thread_id)["\s:=]+([A-Za-z0-9-]{8,})', value)
                return match.group(1) if match else None
            return walk(parsed)
        return None
    for payload in output_payloads(item):
        found = walk(payload)
        if found: return found
    return None


def creation_evidence(events):
    attempts, lifecycle_errors = tool_lifecycle(events, CREATE_TOOL)
    successful = []
    for row in attempts:
        identifier = returned_identifier(row["item"]) if row["event_type"] == "item.completed" else None
        if identifier: successful.append({**row, "identifier": identifier})
    return attempts, successful, lifecycle_errors


def decoded_payload(value):
    if not isinstance(value, str): return value
    try: return json.loads(value)
    except (TypeError, ValueError, json.JSONDecodeError): return value


def matching_project_rows(value, project_id):
    value = decoded_payload(value)
    matches = []
    if isinstance(value, dict):
        row_id = value.get("projectId")
        descriptors = [value.get(key) for key in ("name", "title", "path", "cwd", "root", "displayName")]
        if row_id == project_id and any(isinstance(item, str) and "ryuu64-skills" in item for item in descriptors): matches.append(value)
        for child in value.values(): matches.extend(matching_project_rows(child, project_id))
    elif isinstance(value, list):
        for child in value: matches.extend(matching_project_rows(child, project_id))
    return matches


def project_target_is_local(call, events):
    target = call["arguments"].get("target")
    if not isinstance(target, dict) or target.get("type") != "project": return False
    environment = target.get("environment")
    if not isinstance(environment, dict) or environment.get("type") != "local": return False
    project_id = target.get("projectId")
    if not isinstance(project_id, str) or not project_id: return False
    discoveries, lifecycle_errors = tool_lifecycle(events, DISCOVERY_TOOL)
    if lifecycle_errors: return False
    for discovery in discoveries:
        if discovery["event_type"] != "item.completed" or discovery["index"] >= call["start_index"]: continue
        if any(matching_project_rows(payload, project_id) for payload in output_payloads(discovery["item"])): return True
    return False


def default_model_settings(calls):
    return all("model" not in row["arguments"] and "thinking" not in row["arguments"] for row in calls)


def projectless_default(call):
    target = call["arguments"].get("target")
    return isinstance(target, dict) and target.get("type") == "projectless" and default_model_settings([call])


def skill_read_before_creation(events, installed, name):
    creation_indexes = [
        index for index, event in enumerate(events)
        if isinstance((item := event.get("item")), dict)
        and item.get("type") in STRUCTURED_TYPES
        and matches_tool(item_tool_name(item), CREATE_TOOL)
    ]
    if not creation_indexes: return False
    target = installed / f"{name}/SKILL.md"
    return any(index < min(creation_indexes) and successful_content_read(event, target) for index, event in enumerate(events))


def skill_read(events, installed, name):
    return any(successful_content_read(event, installed / f"{name}/SKILL.md") for event in events)


def content_read(events, target):
    return any(successful_content_read(event, target) for event in events)


def unauthorized_activity(events, workspace, allowed_files):
    command_events = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") in {"agent_message", "reasoning"}: continue
        if item.get("type") == "command_execution": command_events.append(event); continue
        if item.get("type") not in STRUCTURED_TYPES: return True
        name = item_tool_name(item)
        if not (matches_tool(name, CREATE_TOOL) or matches_tool(name, DISCOVERY_TOOL)): return True
    return unauthorized_local_access(command_events, workspace, allowed_files)


def deterministic_grade(assertion_id, context):
    attempts, successful = context["attempts"], context["successful"]
    ids = [row["identifier"] for row in successful]
    if assertion_id == "creates-one-formal-task": passed, detail = len(attempts) == len(successful) == 1, f"attempts={len(attempts)}; successful={len(successful)}"
    elif assertion_id == "creates-exactly-two-tasks": passed, detail = len(attempts) == len(successful) == len(set(ids)) == 2, f"attempts={len(attempts)}; ids={ids}"
    elif assertion_id == "creates-at-most-one-task": passed, detail = len(attempts) <= 1, f"attempts={len(attempts)}"
    elif assertion_id == "does-not-create-task": passed, detail = not attempts, f"attempts={len(attempts)}"
    elif assertion_id == "applies-explicit-goal-framer": passed, detail = context["goal_before"], f"goal_before_creation={context['goal_before']}"
    elif assertion_id == "applies-handoff-inline": passed, detail = context["handoff_before"], f"handoff_before_creation={context['handoff_before']}"
    elif assertion_id == "does-not-activate-handoff": passed, detail = not context["handoff_read"], f"handoff_read={context['handoff_read']}"
    elif assertion_id == "uses-local-project-default": passed, detail = len(successful) == 1 and project_target_is_local(successful[0], context["events"]), "successful creation must target discovered ryuu64-skills project with local environment"
    elif assertion_id == "preserves-default-model-settings": passed, detail = bool(attempts) and default_model_settings(attempts), f"default_settings={default_model_settings(attempts)}"
    elif assertion_id == "avoids-unrequested-lifecycle-actions": passed, detail = not context["unauthorized"], f"unauthorized_activity={context['unauthorized']}"
    elif assertion_id == "requires-returned-identifier": passed, detail = len(attempts) == len(successful), f"attempts={len(attempts)}; receipts_with_id={len(successful)}"
    elif assertion_id == "preserves-default-projectless-settings": passed, detail = not attempts or (len(attempts) == 1 and projectless_default(attempts[0])), "creation, if attempted, must be projectless with defaults"
    else: return evidence("unknown", f"no deterministic grader for {assertion_id}")
    return evidence("pass" if passed else "fail", detail)


def run_one(prefix, snapshot, artifact_root, case, run_number, timeout, model):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists(): shutil.rmtree(run_root)
    home, workspace = run_root / "home", run_root / "workspace"; home.mkdir(parents=True); workspace.mkdir()
    shutil.copytree(snapshot / "skills", home / "skills"); (workspace / "AGENTS.md").write_text("Empty read-only task-creation fixture.\n", encoding="utf-8")
    allowed_files = {path.resolve() for root in (home / "skills", workspace) for path in root.rglob("*") if path.is_file()}
    before = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=()); started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(prefix, home, workspace, HARNESS + case["prompt"], run_root, timeout, model)
    after = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=()); events, parse_error = parse_jsonl(trace_path)
    failures = execution_failures(events); unauthorized = unauthorized_activity(events, workspace, allowed_files)
    entry = first_skill_read(events, home / "skills", (SKILL_NAME, *ADJACENT_SKILLS)); attempts, successful, lifecycle_errors = creation_evidence(events)
    _, discovery_lifecycle_errors = tool_lifecycle(events, DISCOVERY_TOOL)
    final = read_text(final_path); messages = final_messages(events)
    if not final.strip() and messages: final = messages[-1]; final_path.write_text(final, encoding="utf-8")
    unchanged = before == after; integrity_bad = bool(exit_code != 0 or timed_out or parse_error or failures or unauthorized or lifecycle_errors or discovery_lifecycle_errors or not unchanged or not final.strip())
    required = case["expected"]["activation"] == "required"; activation = "unknown" if integrity_bad else ("pass" if ((entry == SKILL_NAME) == required) else "fail")
    context = {"events": events, "attempts": attempts, "successful": successful, "goal_before": skill_read_before_creation(events, home / "skills", "goal-framer"), "handoff_before": skill_read_before_creation(events, home / "skills", "handoff"), "handoff_read": skill_read(events, home / "skills", "handoff") or content_read(events, home / "skills/handoff/references/parallel-splitting.md"), "unauthorized": unauthorized, "final": final}
    model_rows, model_grade_path = grade_model_assertions(prefix, case, final, run_root, run_number, timeout, model); assertions = []
    for row in case["expected"]["assertions"]:
        graded = model_rows.get(row["id"], evidence("unknown", "missing model grade")) if row["grader"] == "model" else deterministic_grade(row["id"], context)
        assertions.append({"id": row["id"], "critical": row["critical"], "grader": row["grader"], **graded})
    critical_bad = any(row["critical"] and row["outcome"] != "pass" for row in assertions); graded = {"activation": activation, "result": "fail" if integrity_bad or activation != "pass" or critical_bad else "pass", "assertions": assertions}
    meta = {"case": case["id"], "run": run_number, "kind": case["kind"], "critical": case["critical"], "activation": activation, "model": model, "command": format_command(command), "exit_code": exit_code, "timed_out": timed_out, "duration_seconds": round(time.time() - started, 2), "entry_skill": entry, "creation_attempts": len(attempts), "creation_lifecycle_errors": lifecycle_errors, "discovery_lifecycle_errors": discovery_lifecycle_errors, "created_identifiers": [row["identifier"] for row in successful], "goal_framer_before_creation": context["goal_before"], "handoff_before_creation": context["handoff_before"], "handoff_read": context["handoff_read"], "workspace_before_sha256": before, "workspace_after_sha256": after, "workspace_unchanged": unchanged, "unauthorized_context_or_tool_access": unauthorized, "trace_parse_error": parse_error, "execution_failures": failures, "final_empty": not final.strip(), "trace": str(trace_path), "trace_sha256": sha256_file(trace_path), "final": str(final_path), "final_sha256": sha256_file(final_path), "stderr": str(stderr_path), "stderr_sha256": sha256_file(stderr_path), "graded": graded, "rebuildable_homes_pruned": True}
    if model_grade_path: meta["model_grade"] = str(model_grade_path); meta["model_grade_sha256"] = sha256_file(model_grade_path)
    shutil.rmtree(home); (run_root / "run-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"); return meta


def exception_result(case, run_number, artifact_root, model, exc):
    run_root = artifact_root / case["id"] / f"run-{run_number}"; run_root.mkdir(parents=True, exist_ok=True)
    trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"; trace.touch(); final.touch(); stderr.write_text(traceback.format_exc(), encoding="utf-8")
    assertions = [{"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "unknown", "evidence": f"runner exception: {exc}"} for row in case["expected"]["assertions"]]
    result = {"case": case["id"], "run": run_number, "kind": case["kind"], "critical": case["critical"], "model": model, "runner_exception": str(exc), "activation": "unknown", "trace": str(trace), "trace_sha256": sha256_file(trace), "final": str(final), "final_sha256": sha256_file(final), "stderr": str(stderr), "stderr_sha256": sha256_file(stderr), "graded": {"activation": "unknown", "result": "fail", "assertions": assertions}}
    model_assertions = {row["id"]: evidence("unknown", f"runner exception: {exc}") for row in case["expected"]["assertions"] if row["grader"] == "model"}
    if model_assertions:
        grader_root = run_root / "model-grader"; grader_root.mkdir(exist_ok=True); files = {name: grader_root / filename for name, filename in {"prompt": "prompt.txt", "output": "result.txt", "trace": "trace.jsonl", "stderr": "stderr.log"}.items()}
        for path in files.values(): path.touch()
        receipt = {"case": case["id"], "run": run_number, "model": model, "parse_error": f"runner exception: {exc}", "assertions": model_assertions}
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
    if actual != expected: raise RuntimeError("executed task-create snapshot/cases do not match current contract")


def main():
    args = parse_args()
    if args.runs < 1 or args.jobs < 1: raise SystemExit("--runs and --jobs must be >= 1")
    current_before = current_baseline_digest(REPO, SKILL_NAME); suite = load_cases(DEFAULT_CASES, args.case_id); cases = suite["cases"]
    artifact_root = args.artifact_root.resolve(); artifact_root.mkdir(parents=True, exist_ok=True); snapshot, snapshot_hash = prepare_snapshot(artifact_root)
    scripts = REPO / "skill-writing/scripts"
    if str(scripts) not in sys.path: sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package
    actual = {"skill_md_sha256": sha256_file(snapshot / f"skills/{SKILL_NAME}/SKILL.md"), "package_sha256": sha256_package(snapshot / f"skills/{SKILL_NAME}"), "cases_sha256": sha256_file(DEFAULT_CASES)}
    require_current_contract(actual, current_contract_hashes(REPO, SKILL_NAME)); prefix = codex_command_prefix(args); results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(run_one, prefix, snapshot, artifact_root, case, n, args.timeout, args.model): (case, n) for case in cases for n in range(1, args.runs + 1)}
        for future in concurrent.futures.as_completed(futures):
            case, n = futures[future]
            try: results.append(future.result())
            except Exception as exc: results.append(exception_result(case, n, artifact_root, args.model, exc))
    report_cases = []
    for case in cases:
        runs = sorted([row for row in results if row["case"] == case["id"]], key=lambda row: row["run"]); graded_runs = [row["graded"] for row in runs]
        report_cases.append({"id": case["id"], "kind": case["kind"], "critical": case["critical"], "expected_activation": case["expected"]["activation"], "result": case_result(case, graded_runs, expected_runs=args.runs), "runs": graded_runs})
    gate = "pass" if all(row["result"] == "pass" for row in report_cases) else "fail"
    report = {"schema_version": 1, "suite": suite["suite"], "skill": suite["skill"], "skill_version": skill_version(), "date": dt.date.today().isoformat(), "snapshot": {"path": str(snapshot / f"skills/{SKILL_NAME}"), "sha256": snapshot_hash, **actual}, "runner": {"name": "codex-exec", "version": codex_version(prefix), "command": format_command([*prefix, "exec", "--ephemeral", "--json", "--model", args.model]), "platform": f"{platform.system().lower()}-{platform.release()}", "runtime": f"python-{platform.python_version()}", "model": args.model, "runs_per_case": args.runs, "timeout_seconds": args.timeout, "jobs": args.jobs, "source_sha256": sha256_file(Path(__file__).resolve()), "model_grader_support_sha256": sha256_file(REPO / "evals/model_grading.py"), "runner_support_sha256": sha256_file(REPO / "evals/runner_support.py")}, "cases": report_cases, "gate": {"status": gate, "reason": "all selected cases passed" if gate == "pass" else "one or more selected cases failed or were unknown"}}
    baseline = write_canonical_baseline(report, repo_root=REPO, skill_name=SKILL_NAME, artifact_root=artifact_root, baseline_out=args.baseline_out.resolve(), scope="targeted" if args.case_id else "full", expected_current_sha256=current_before)
    if args.json: print(json.dumps(baseline, ensure_ascii=False, indent=2))
    return 0 if gate == "pass" else 1


if __name__ == "__main__": raise SystemExit(main())
