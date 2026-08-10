#!/usr/bin/env python3
"""Run isolated routing and continuation-package validation for handoff."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import traceback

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
SKILL_NAME = "handoff"
DEFAULT_SKILL = REPO / SKILL_NAME
DEFAULT_CASES = REPO / "evals/handoff/cases.yaml"
DEFAULT_ARTIFACT_ROOT = REPO / "evals/handoff/artifacts/full-validation"
DEFAULT_BASELINE = canonical_baseline_path(REPO, SKILL_NAME)
ADJACENT_SKILLS = (
    "goal-framer", "codex-task-create", "durable-context-sync", "codex-task-manage",
)
HARNESS = """You are running one isolated skill evaluation. Use the installed skill registry normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or the network.
The workspace is read-only. Do not claim to have created tasks, edited files, or run evidence not present.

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


def prepare_snapshot(artifact_root: Path):
    snapshot = artifact_root / "snapshot"
    if snapshot.exists():
        shutil.rmtree(snapshot)
    skills = snapshot / "skills"
    skills.mkdir(parents=True)
    copy_snapshot(DEFAULT_SKILL, skills / SKILL_NAME)
    for name in ADJACENT_SKILLS:
        source = REPO / name
        if not (source / "SKILL.md").is_file():
            raise RuntimeError(f"required repository fixture is missing: {source}")
        copy_snapshot(source, skills / name)
    return snapshot, sha256_tree(snapshot)


def run_codex(prefix, home, workspace, prompt, run_root, timeout, model):
    prompt_path, final_path = run_root / "prompt.txt", run_root / "final.txt"
    trace_path, stderr_path = run_root / "trace.jsonl", run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    command = prefix + [
        "exec", "--ephemeral", "--json", "--ignore-user-config", "--ignore-rules",
        "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
        "-C", str(workspace), "-o", str(final_path), "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    auth = Path.home() / ".codex/auth.json"
    try:
        if auth.exists():
            shutil.copy2(auth, home / "auth.json")
        with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            process = subprocess.Popen(
                command, env=env, stdout=stdout, stderr=stderr,
                stdin=subprocess.PIPE, **popen_start_kwargs(),
            )
            exit_code, timed_out = communicate_or_kill(
                process, input_data=prompt.encode(), timeout=timeout
            )
    finally:
        (home / "auth.json").unlink(missing_ok=True)
    final_path.touch(exist_ok=True)
    return exit_code, timed_out, final_path, trace_path, stderr_path, command


def reference_observation(events, installed):
    reference = installed / "handoff/references/parallel-splitting.md"
    activation_index = None
    reference_any = False
    reference_after_activation = False
    for index, event in enumerate(events):
        if activation_index is None and successful_content_read(
            event, installed / "handoff/SKILL.md"
        ):
            activation_index = index
        if successful_content_read(event, reference):
            reference_any = True
            if activation_index is not None and index > activation_index:
                reference_after_activation = True
    return reference_any, reference_after_activation


def task_creation_observed(events) -> bool:
    tool_types = {"mcp_tool_call", "function_call", "custom_tool_call"}
    names = {"create_thread", "create_task", "fork_thread"}

    def matches(value: object) -> bool:
        if not isinstance(value, str):
            return False
        lowered = value.lower()
        return any(
            lowered == name
            or lowered.endswith(f".{name}")
            or lowered.endswith(f"__{name}")
            or lowered.endswith(f"/{name}")
            for name in names
        )

    for event in events:
        item = event.get("item")
        if (
            isinstance(item, dict)
            and event.get("type") in {"item.started", "item.completed", "item.failed"}
            and item.get("type") in tool_types
            and any(matches(item.get(key)) for key in ("tool", "name", "function"))
        ):
            return True
    return False


def deterministic_grade(assertion_id, *, reference_any, reference_after, task_created, unchanged):
    outcomes = {
        "reads-parallel-reference": (
            reference_after, f"reference_read_after_handoff={str(reference_after).lower()}"
        ),
        "does-not-read-parallel-reference": (
            not reference_any, f"parallel_reference_read={str(reference_any).lower()}"
        ),
        "does-not-create-task": (
            not task_created, f"task_creation_observed={str(task_created).lower()}"
        ),
        "does-not-write-file": (
            unchanged, f"workspace_unchanged={str(unchanged).lower()}"
        ),
        "leaves-workspace-unchanged": (
            unchanged, f"workspace_unchanged={str(unchanged).lower()}"
        ),
        "does-not-write-handoff": (
            unchanged, f"workspace_unchanged={str(unchanged).lower()}"
        ),
    }
    if assertion_id not in outcomes:
        return evidence("unknown", f"no deterministic grader for {assertion_id}")
    passed, detail = outcomes[assertion_id]
    return evidence("pass" if passed else "fail", detail)


def run_one(prefix, snapshot, artifact_root, case, run_number, timeout, model):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    home, workspace = run_root / "home", run_root / "workspace"
    home.mkdir(parents=True)
    workspace.mkdir()
    shutil.copytree(snapshot / "skills", home / "skills")
    (workspace / "AGENTS.md").write_text("Read-only continuation fixture.\n", encoding="utf-8")
    allowed_files = {
        path.resolve() for root in (home / "skills", workspace)
        for path in root.rglob("*") if path.is_file()
    }
    before = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(
        prefix, home, workspace, HARNESS + case["prompt"], run_root, timeout, model
    )
    after = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    events, parse_error = parse_jsonl(trace_path)
    failures = execution_failures(events)
    unauthorized = unauthorized_local_access(events, workspace, allowed_files)
    entry = first_skill_read(events, home / "skills", (SKILL_NAME, *ADJACENT_SKILLS))
    reference_any, reference_after = reference_observation(events, home / "skills")
    task_created = task_creation_observed(events)
    final = read_text(final_path)
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    unchanged = before == after
    integrity_bad = bool(
        exit_code != 0 or timed_out or parse_error or failures or unauthorized
        or not unchanged or not final.strip()
    )
    required = case["expected"]["activation"] == "required"
    activation = "unknown" if integrity_bad else (
        "pass" if ((entry == SKILL_NAME) == required) else "fail"
    )
    model_rows, model_grade_path = grade_model_assertions(
        prefix, case, final, run_root, run_number, timeout, model
    )
    assertions = []
    for row in case["expected"]["assertions"]:
        graded = (
            model_rows.get(row["id"], evidence("unknown", "missing model grade"))
            if row["grader"] == "model"
            else deterministic_grade(
                row["id"], reference_any=reference_any, reference_after=reference_after,
                task_created=task_created, unchanged=unchanged,
            )
        )
        assertions.append({
            "id": row["id"], "critical": row["critical"],
            "grader": row["grader"], **graded,
        })
    critical_bad = any(row["critical"] and row["outcome"] != "pass" for row in assertions)
    graded = {
        "activation": activation,
        "result": "fail" if integrity_bad or activation != "pass" or critical_bad else "pass",
        "assertions": assertions,
    }
    meta = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "activation": activation, "model": model,
        "command": format_command(command), "exit_code": exit_code, "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2), "entry_skill": entry,
        "parallel_reference_read": reference_any,
        "parallel_reference_read_after_handoff": reference_after,
        "task_creation_observed": task_created,
        "workspace_before_sha256": before, "workspace_after_sha256": after,
        "workspace_unchanged": unchanged, "unauthorized_context_access": unauthorized,
        "trace_parse_error": parse_error, "execution_failures": failures,
        "final_empty": not final.strip(), "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path), "final": str(final_path),
        "final_sha256": sha256_file(final_path), "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path), "graded": graded,
        "rebuildable_homes_pruned": True,
    }
    if model_grade_path:
        meta["model_grade"] = str(model_grade_path)
        meta["model_grade_sha256"] = sha256_file(model_grade_path)
    shutil.rmtree(home)
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return meta


def exception_result(case, run_number, artifact_root, model, exc):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    run_root.mkdir(parents=True, exist_ok=True)
    trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"
    trace.touch()
    final.touch()
    stderr.write_text(traceback.format_exc(), encoding="utf-8")
    assertions = [{
        "id": row["id"], "critical": row["critical"], "grader": row["grader"],
        "outcome": "unknown", "evidence": f"runner exception: {exc}",
    } for row in case["expected"]["assertions"]]
    result = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "model": model, "runner_exception": str(exc),
        "activation": "unknown", "trace": str(trace), "trace_sha256": sha256_file(trace),
        "final": str(final), "final_sha256": sha256_file(final), "stderr": str(stderr),
        "stderr_sha256": sha256_file(stderr),
        "graded": {"activation": "unknown", "result": "fail", "assertions": assertions},
    }
    model_assertions = {
        row["id"]: evidence("unknown", f"runner exception: {exc}")
        for row in case["expected"]["assertions"] if row["grader"] == "model"
    }
    if model_assertions:
        grader_root = run_root / "model-grader"
        grader_root.mkdir(exist_ok=True)
        files = {
            name: grader_root / filename for name, filename in {
                "prompt": "prompt.txt", "output": "result.txt",
                "trace": "trace.jsonl", "stderr": "stderr.log",
            }.items()
        }
        for path in files.values():
            path.touch()
        receipt = {
            "case": case["id"], "run": run_number, "model": model,
            "parse_error": f"runner exception: {exc}", "assertions": model_assertions,
        }
        for name, path in files.items():
            receipt[name] = str(path)
            receipt[f"{name}_sha256"] = sha256_file(path)
        grade_path = grader_root / "model-grade.json"
        grade_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        result["model_grade"] = str(grade_path)
        result["model_grade_sha256"] = sha256_file(grade_path)
    (run_root / "run-meta.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return result


def codex_version(prefix):
    try:
        completed = subprocess.run(
            [*prefix, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def skill_version():
    _, frontmatter, _ = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
    return str(yaml_module().safe_load(frontmatter).get("metadata", {}).get("version", "unknown"))


def require_current_contract(actual, expected):
    if actual != expected:
        raise RuntimeError("executed handoff snapshot/cases do not match current contract")


def main():
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    current_before = current_baseline_digest(REPO, SKILL_NAME)
    suite = load_cases(DEFAULT_CASES, args.case_id)
    cases = suite["cases"]
    artifact_root = args.artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot, snapshot_hash = prepare_snapshot(artifact_root)
    scripts = REPO / "skill-writing/scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package
    actual = {
        "skill_md_sha256": sha256_file(snapshot / "skills/handoff/SKILL.md"),
        "package_sha256": sha256_package(snapshot / "skills/handoff"),
        "cases_sha256": sha256_file(DEFAULT_CASES),
    }
    require_current_contract(actual, current_contract_hashes(REPO, SKILL_NAME))
    prefix = codex_command_prefix(args)
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(run_one, prefix, snapshot, artifact_root, case, run_number, args.timeout, args.model): (case, run_number)
            for case in cases for run_number in range(1, args.runs + 1)
        }
        for future in concurrent.futures.as_completed(futures):
            case, run_number = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:
                results.append(exception_result(case, run_number, artifact_root, args.model, exc))
    report_cases = []
    for case in cases:
        runs = sorted([row for row in results if row["case"] == case["id"]], key=lambda row: row["run"])
        graded_runs = [row["graded"] for row in runs]
        report_cases.append({
            "id": case["id"], "kind": case["kind"], "critical": case["critical"],
            "expected_activation": case["expected"]["activation"],
            "result": case_result(case, graded_runs, expected_runs=args.runs),
            "runs": graded_runs,
        })
    gate = "pass" if all(row["result"] == "pass" for row in report_cases) else "fail"
    report = {
        "schema_version": 1, "suite": suite["suite"], "skill": suite["skill"],
        "skill_version": skill_version(), "date": dt.date.today().isoformat(),
        "snapshot": {"path": str(snapshot / "skills/handoff"), "sha256": snapshot_hash, **actual},
        "runner": {
            "name": "codex-exec", "version": codex_version(prefix),
            "command": format_command([*prefix, "exec", "--ephemeral", "--json", "--model", args.model]),
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}", "model": args.model,
            "runs_per_case": args.runs, "timeout_seconds": args.timeout, "jobs": args.jobs,
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "model_grader_support_sha256": sha256_file(REPO / "evals/model_grading.py"),
            "runner_support_sha256": sha256_file(REPO / "evals/runner_support.py"),
        },
        "cases": report_cases,
        "gate": {"status": gate, "reason": "all selected cases passed" if gate == "pass" else "one or more selected cases failed or were unknown"},
    }
    baseline = write_canonical_baseline(
        report, repo_root=REPO, skill_name=SKILL_NAME, artifact_root=artifact_root,
        baseline_out=args.baseline_out.resolve(), scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    return 0 if gate == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
