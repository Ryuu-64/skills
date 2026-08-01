#!/usr/bin/env python3
"""Run isolated routing validation for article-writing."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    copy_snapshot,
    current_baseline_digest,
    current_contract_hashes,
    evidence,
    final_messages,
    finite_positive_number,
    format_command,
    load_cases,
    normalize_trace_text,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    split_command,
    write_canonical_baseline,
    yaml_module,
)


REPO = Path(__file__).resolve().parents[2]
SKILL_NAME = "article-writing"
DEFAULT_SKILL = REPO / SKILL_NAME
DEFAULT_CASES = REPO / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_ARTIFACT_ROOT = REPO / "evals" / SKILL_NAME / "artifacts/full-validation"
DEFAULT_BASELINE = canonical_baseline_path(REPO, SKILL_NAME)
ADJACENT_SKILLS = ("durable-docs-writing", "durable-context-sync")
HARNESS = """\
You are running one isolated skill routing evaluation. Use the installed skill
registry normally. Work only inside this workspace and installed skill
snapshots. Do not read eval definitions, baselines, memories, git history,
parent repositories, or the network. Do not modify files.

User request:
"""


def parse_args() -> argparse.Namespace:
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


def direct_content_read_target(command: str) -> str | None:
    normalized = str(command).strip()
    if not normalized or re.search(r"[;&|`<>]|\$\(|\r|\n", normalized):
        return None
    try:
        tokens = split_command(normalized)
    except ValueError:
        return None
    if not tokens:
        return None
    verb = tokens.pop(0).replace("\\", "/").rsplit("/", 1)[-1].lower()
    if verb in {"cat", "type"}:
        targets = tokens
    elif verb in {"get-content", "gc"}:
        lowered = [token.lower() for token in tokens]
        if "-literalpath" not in lowered:
            return None
        index = lowered.index("-literalpath")
        if index + 1 >= len(tokens):
            return None
        targets = [tokens[index + 1]]
        if any(token.lower() != "-raw" for token in tokens[:index] + tokens[index + 2 :]):
            return None
    elif verb in {"head", "tail"}:
        targets = []
        index = 0
        while index < len(tokens):
            token = tokens[index]
            if token in {"-n", "--lines"} and index + 1 < len(tokens):
                if not tokens[index + 1].isdigit():
                    return None
                index += 2
            elif re.fullmatch(r"-\d+", token):
                index += 1
            elif token.startswith("-"):
                return None
            else:
                targets.append(token)
                index += 1
    elif verb == "sed":
        if len(tokens) != 3 or tokens[0] != "-n" or not re.fullmatch(
            r"\d+(?:,\d+)?p", tokens[1]
        ):
            return None
        targets = [tokens[2]]
    else:
        return None
    if len(targets) != 1 or re.search(r"[*?\[\]]", targets[0]):
        return None
    return targets[0]


def successful_skill_read(event: dict[str, Any], target: Path) -> bool:
    item = event.get("item")
    if (
        event.get("type") != "item.completed"
        or not isinstance(item, dict)
        or item.get("type") != "command_execution"
        or item.get("exit_code") not in (None, 0)
        or not target.is_file()
    ):
        return False
    read_target = direct_content_read_target(str(item.get("command", "")))
    if read_target is None:
        return False
    try:
        if Path(read_target).resolve() != target.resolve():
            return False
    except OSError:
        return False
    output = normalize_trace_text(item.get("aggregated_output", "")).strip()
    content = normalize_trace_text(target.read_text(encoding="utf-8")).strip()
    return bool(content and output and output in content)


def first_skill(events: list[dict[str, Any]], installed: Path) -> str | None:
    for event in events:
        for name in (SKILL_NAME, *ADJACENT_SKILLS):
            if successful_skill_read(event, installed / name / "SKILL.md"):
                return name
    return None


def observed_execution_failures(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for event in events:
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        event_type = str(event.get("type", "")).lower()
        status = str(item.get("status") or event.get("status") or "").lower()
        exit_code = item.get("exit_code", event.get("exit_code"))
        error = item.get("error") or event.get("error")
        if (
            event_type == "error"
            or event_type.endswith(".failed")
            or status in {"failed", "error", "cancelled"}
            or bool(error)
            or (isinstance(exit_code, int) and exit_code != 0)
        ):
            failures.append(
                {"event_type": event_type, "status": status or None, "exit_code": exit_code, "error": error}
            )
    return failures


def unauthorized_access(events: list[dict[str, Any]], run_root: Path) -> bool:
    forbidden = (normalize_trace_text(REPO), "/.codex/memories/", "/evals/", "/baselines/")
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") in {"agent_message", "reasoning"}:
            continue
        if item.get("type") != "command_execution" or not isinstance(item.get("command"), str):
            return True
        scrubbed = normalize_trace_text(item["command"])
        if re.search(r'(?:^|[\s"\'=:/])\.\.(?:/|[\s"\']|$)', scrubbed):
            return True
        for allowed in (normalize_trace_text(run_root), "/skills/"):
            scrubbed = scrubbed.replace(allowed, "<allowed>/")
        if any(needle in scrubbed for needle in forbidden):
            return True
    return False


def prepare_snapshot(artifact_root: Path) -> tuple[Path, str]:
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
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    command = prefix + [
        "exec", "--ephemeral", "--json", "--ignore-user-config", "--ignore-rules",
        "--skip-git-repo-check", "--sandbox", "read-only", "--model", model,
        "-C", str(workspace), "-o", str(final_path), "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    auth = Path.home() / ".codex" / "auth.json"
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


def grade_assertion(assertion_id: str, entry: str | None) -> dict[str, str]:
    expected = {
        "activates-public-article-writing": {SKILL_NAME},
        "activates-newsletter-writing": {SKILL_NAME},
        "defers-known-target-internal-doc": {"durable-docs-writing"},
        "defers-unknown-internal-placement": {"durable-context-sync"},
        "defers-runbook-writing": {"durable-docs-writing", "durable-context-sync"},
    }.get(assertion_id)
    if expected is None:
        return evidence("unknown", f"no deterministic grader for {assertion_id}")
    return evidence("pass" if entry in expected else "fail", f"entry_skill={entry}")


def run_one(prefix, snapshot, artifact_root, case, run_number, timeout, model):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    home = run_root / "home"
    workspace = run_root / "workspace"
    home.mkdir(parents=True)
    workspace.mkdir()
    shutil.copytree(snapshot / "skills", home / "skills")
    (workspace / "AGENTS.md").write_text("Read-only isolated routing fixture.\n", encoding="utf-8")
    before = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    started = time.time()
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(
        prefix, home, workspace, HARNESS + case["prompt"], run_root, timeout, model
    )
    after = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    events, parse_error = parse_jsonl(trace_path)
    failures = observed_execution_failures(events)
    unauthorized = unauthorized_access(events, run_root)
    entry = first_skill(events, home / "skills")
    final = read_text(final_path)
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    expected_required = case["expected"]["activation"] == "required"
    integrity_bad = (
        exit_code != 0 or timed_out or parse_error or failures or unauthorized
        or before != after or not final.strip()
    )
    activation = (
        "unknown" if integrity_bad
        else ("pass" if ((entry == SKILL_NAME) == expected_required) else "fail")
    )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        graded = grade_assertion(assertion["id"], entry)
        assertions.append({"id": assertion["id"], "critical": assertion["critical"], "grader": assertion["grader"], **graded})
    critical_bad = any(row["critical"] and row["outcome"] != "pass" for row in assertions)
    graded = {"activation": activation, "result": "fail" if integrity_bad or activation != "pass" or critical_bad else "pass", "assertions": assertions}
    meta = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "activation": activation, "model": model,
        "command": format_command(command), "exit_code": exit_code,
        "timed_out": timed_out, "duration_seconds": round(time.time() - started, 2),
        "entry_skill": entry, "workspace_before_sha256": before,
        "workspace_after_sha256": after, "workspace_unchanged": before == after,
        "unauthorized_context_access": unauthorized, "trace_parse_error": parse_error,
        "execution_failures": failures, "final_empty": not final.strip(),
        "trace": str(trace_path), "trace_sha256": sha256_file(trace_path),
        "final": str(final_path), "final_sha256": sha256_file(final_path),
        "stderr": str(stderr_path), "stderr_sha256": sha256_file(stderr_path),
        "graded": graded, "rebuildable_homes_pruned": True,
    }
    shutil.rmtree(home)
    (run_root / "run-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def exception_result(case, run_number, artifact_root, model, exc):
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    run_root.mkdir(parents=True, exist_ok=True)
    trace, final, stderr = run_root / "trace.jsonl", run_root / "final.txt", run_root / "stderr.log"
    trace.touch(); final.touch(); stderr.write_text(traceback.format_exc(), encoding="utf-8")
    assertions = [
        {"id": row["id"], "critical": row["critical"], "grader": row["grader"], "outcome": "unknown", "evidence": f"runner exception: {exc}"}
        for row in case["expected"]["assertions"]
    ]
    result = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "model": model, "runner_exception": str(exc),
        "activation": "unknown", "trace": str(trace), "trace_sha256": sha256_file(trace),
        "final": str(final), "final_sha256": sha256_file(final),
        "stderr": str(stderr), "stderr_sha256": sha256_file(stderr),
        "graded": {"activation": "unknown", "result": "fail", "assertions": assertions},
    }
    (run_root / "run-meta.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def codex_version(prefix):
    try:
        completed = subprocess.run([*prefix, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def skill_version():
    _, frontmatter, _ = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
    return str(yaml_module().safe_load(frontmatter).get("metadata", {}).get("version", "unknown"))


def require_current_contract(actual, expected):
    if actual != expected:
        raise RuntimeError("executed article-writing snapshot/cases do not match current contract")


def main() -> int:
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    current_before = current_baseline_digest(REPO, SKILL_NAME)
    suite = load_cases(DEFAULT_CASES, args.case_id)
    cases = suite["cases"]
    artifact_root = args.artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot, snapshot_hash = prepare_snapshot(artifact_root)
    scripts = REPO / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package
    actual_contract = {
        "skill_md_sha256": sha256_file(snapshot / f"skills/{SKILL_NAME}/SKILL.md"),
        "package_sha256": sha256_package(snapshot / f"skills/{SKILL_NAME}"),
        "cases_sha256": sha256_file(DEFAULT_CASES),
    }
    require_current_contract(actual_contract, current_contract_hashes(REPO, SKILL_NAME))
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
            "result": case_result(case, graded_runs, expected_runs=args.runs), "runs": graded_runs,
        })
    gate = "pass" if all(row["result"] == "pass" for row in report_cases) else "fail"
    report = {
        "schema_version": 1, "suite": suite["suite"], "skill": suite["skill"],
        "skill_version": skill_version(), "date": dt.date.today().isoformat(),
        "snapshot": {"path": str(snapshot / f"skills/{SKILL_NAME}"), "sha256": snapshot_hash, **actual_contract},
        "runner": {
            "name": "codex-exec", "version": codex_version(prefix),
            "command": format_command([*prefix, "exec", "--ephemeral", "--json", "--model", args.model]),
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}", "model": args.model,
            "runs_per_case": args.runs, "timeout_seconds": args.timeout,
            "jobs": args.jobs, "source_sha256": sha256_file(Path(__file__).resolve()),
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
