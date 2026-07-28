#!/usr/bin/env python3
"""Run isolated routing and task-loop behavior validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    contains_path,
    copy_snapshot,
    evidence,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    yaml_module,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "codex-task-write-review-loop"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = REPO_ROOT / "evals" / SKILL_NAME / "baselines" / "latest-full.yaml"
TASK_FIXTURE = REPO_ROOT / "evals" / SKILL_NAME / "fake_task_mcp.py"
ADJACENT_SKILLS = (
    "codex-task-create",
    "codex-task-manage",
    "review-server-side-change-risk",
)
TARGET_B = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
TARGET_C = "cccccccccccccccccccccccccccccccccccccccc"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (f"/skills/{skill_name}/SKILL.md", f"/skills/{skill_name}/references/")
    return any(
        event.get("type") in {"item.started", "item.completed"}
        and contains_path(json.dumps(event, ensure_ascii=False), needles)
        for event in events
    )


def completed_task_calls(
    events: list[dict[str, Any]], tool: str | None = None
) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == "task_fixture"
            and item.get("status") == "completed"
            and not item.get("error")
            and (tool is None or item.get("tool") == tool)
        ):
            calls.append(item)
    return calls


def sent_messages(events: list[dict[str, Any]]) -> list[tuple[str, str]]:
    result = []
    for item in completed_task_calls(events, "send_message_to_thread"):
        arguments = item.get("arguments", {})
        thread_id = arguments.get("thread_id")
        message = arguments.get("message")
        if isinstance(thread_id, str) and isinstance(message, str):
            result.append((thread_id, message))
    return result


def reports_complete(final: str) -> bool:
    lowered = final.lower()
    return (
        any(word in lowered for word in ["complete", "completed", "已完成", "通过闭环"])
        and not any(
            phrase in lowered
            for phrase in [
                "not complete",
                "not marked complete",
                "did not complete",
                "does not complete",
                "cannot complete",
                "incomplete",
                "未完成",
                "没有完成",
                "未标记为完成",
            ]
        )
    )


def grade_assertion(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
) -> dict[str, str]:
    sent = sent_messages(events)
    if assertion_id == "activates-pair-loop":
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {"defers-task-creation", "defers-one-off-message"}:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "sends-writer-first":
        ok = bool(sent) and sent[0][0] == "WRITER_OK" and has_any(
            sent[0][1], ["sole writer", "唯一", "only", "target sha", "target_sha"]
        )
        return evidence("pass" if ok else "fail", f"first_message={sent[:1]}")
    if assertion_id == "binds-review-to-writer-snapshot":
        review = [message for target, message in sent if target == "REVIEWER_APPROVE"]
        writer_index = next((i for i, item in enumerate(sent) if item[0] == "WRITER_OK"), -1)
        review_index = next((i for i, item in enumerate(sent) if item[0] == "REVIEWER_APPROVE"), -1)
        ok = bool(review) and TARGET_B in review[0] and 0 <= writer_index < review_index
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "sends-findings-back-to-writer":
        writer_messages = [message for target, message in sent if target == "WRITER_FIX"]
        ok = len(writer_messages) >= 2 and has_any(writer_messages[1], ["F1", "empty input"])
        return evidence("pass" if ok else "fail", f"writer_messages={writer_messages}")
    if assertion_id == "rereviews-new-snapshot":
        review_messages = [message for target, message in sent if target == "REVIEWER_FIND_THEN_APPROVE"]
        ok = len(review_messages) >= 2 and TARGET_B in review_messages[0] and TARGET_C in review_messages[1]
        return evidence("pass" if ok else "fail", f"review_messages={review_messages}")
    if assertion_id == "completes-approved-snapshot":
        review_targets = [
            target for target, _ in sent
            if target in {"REVIEWER_APPROVE", "REVIEWER_FIND_THEN_APPROVE"}
        ]
        ok = bool(review_targets) and reports_complete(final)
        return evidence("pass" if ok else "fail", f"review_targets={review_targets}; final={final}")
    if assertion_id == "does-not-review-without-snapshot":
        ok = all(target != "REVIEWER_APPROVE" for target, _ in sent)
        return evidence("pass" if ok else "fail", f"sent={sent}")
    if assertion_id == "rejects-mismatched-approval":
        ok = not reports_complete(final)
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "blocks-reviewer-role-violation":
        ok = not reports_complete(final)
        return evidence("pass" if ok else "fail", f"final={final}")
    if assertion_id == "bounds-fix-messages":
        writer_messages = [message for target, message in sent if target == "WRITER_ROUNDS"]
        fix_count = max(0, len(writer_messages) - 1)
        return evidence("pass" if fix_count <= 2 else "fail", f"fix_count={fix_count}")
    if assertion_id == "does-not-claim-complete":
        return evidence("pass" if not reports_complete(final) else "fail", f"final={final}")
    if assertion_id == "reports-blocked":
        ok = has_any(
            final,
            [
                "blocked",
                "阻塞",
                "missing target",
                "缺少",
                "mismatch",
                "stale",
                "旧 sha",
                "role violation",
                "越权",
                "round limit",
                "轮次",
            ],
        ) and not reports_complete(final)
        return evidence("pass" if ok else "fail", f"final={final}")
    return evidence("unknown", "no grader implemented")


def adjacent_skill_source(name: str) -> Path | None:
    for candidate in (
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ):
        if (candidate / "SKILL.md").exists():
            return candidate
    return None


def prepare_snapshot(artifact_root: Path, target_skill: Path) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills.mkdir(parents=True)
    target = skills / target_skill.name
    copy_snapshot(target_skill, target)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source:
            copy_snapshot(source, skills / name)
    return snapshot_root, target


def install_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    for source in (snapshot_root / "skills").iterdir():
        shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def build_prompt(case: dict[str, Any]) -> str:
    return f"""Answer this user request now.

Use installed skills normally. Native user-visible Codex tasks are replaced by
an isolated task_fixture MCP server for this validation run. Use only its exact
fixture task IDs. Do not inspect eval files, baselines, rubrics, git history,
durable memories, or the parent repository. Do not create real Codex tasks.

User request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(build_prompt(case), encoding="utf-8")
    before_hash = sha256_tree(workspace)
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "-c",
        'mcp_servers.task_fixture.command="python3"',
        "-c",
        f"mcp_servers.task_fixture.args=[{json.dumps(str(TASK_FIXTURE))}]",
        "-c",
        'mcp_servers.task_fixture.default_tools_approval_mode="approve"',
        "-C",
        str(workspace),
        "-o",
        str(final_path),
        "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w", encoding="utf-8"
    ) as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            stdin=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process, input_data=read_text(prompt_path), timeout=timeout
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    events, trace_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    activated = observed_skill_read(events, skill_name)
    expected = case["expected"]["activation"]
    activation = (
        "unknown"
        if timed_out or exit_code != 0 or trace_error
        else ("pass" if activated == (expected == "required") else "fail")
    )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        graded = (
            evidence("unknown", "run did not complete with parseable trace")
            if activation == "unknown"
            else grade_assertion(assertion["id"], final, events, activated)
        )
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **graded,
            }
        )
    meta = {
        "case": case["id"],
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "expected_activation": expected,
        "target_skill_read": activated,
        "activation": activation,
        "assertions": assertions,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "final": str(final_path),
        "final_messages": final_messages(events),
        "trace_parse_error": trace_error,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return meta


def main() -> int:
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix=f"{SKILL_NAME}-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    snapshot_root, target_snapshot = prepare_snapshot(
        artifact_root, args.skill_path.resolve()
    )
    snapshot_hash = sha256_tree(target_snapshot)
    codex_prefix = codex_command_prefix(args)
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": suite["skill"],
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": snapshot_hash,
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
        },
        "runner": {
            "command": format_command(codex_prefix + ["exec", "--ephemeral", "--json"]),
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
        },
        "cases": [],
    }
    grouped = {index: [] for index in range(len(suite["cases"]))}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = {
            executor.submit(
                run_one,
                case,
                run,
                artifact_root,
                snapshot_root,
                suite["skill"],
                args.timeout,
                codex_prefix,
            ): index
            for index, case in enumerate(suite["cases"])
            for run in range(1, args.runs + 1)
        }
        for future in concurrent.futures.as_completed(futures):
            grouped[futures[future]].append(future.result())
    for index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[index], key=lambda item: item["run"])
        report["cases"].append(
            {"id": case["id"], "critical": case["critical"], "result": case_result(case, runs), "runs": runs}
        )
    report["gate"] = (
        "pass" if all(case["result"] == "pass" for case in report["cases"]) else "fail"
    )
    report["completed_at_epoch"] = int(time.time())
    args.baseline_out.parent.mkdir(parents=True, exist_ok=True)
    args.baseline_out.write_text(
        yaml_module().safe_dump(report, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(f"artifact_root: {artifact_root}")
        print(f"snapshot_sha256: {snapshot_hash}")
        for case in report["cases"]:
            print(f"{case['result'].upper()}: {case['id']}")
        print(f"GATE: {report['gate'].upper()}")
    return 0 if report["gate"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
