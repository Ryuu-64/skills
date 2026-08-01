#!/usr/bin/env python3
"""Run clean routing activation checks for verification-before-completion.

The runner executes Codex in an empty temporary workspace with user config and
project rules ignored. Activation is observed from JSONL command traces: a run
is considered to have activated this skill only when the trace reads the
installed target skill or one of its references.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import re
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
    canonical_baseline_path,
    case_result,
    codex_command_prefix,
    communicate_or_kill,
    contains_path,
    copy_snapshot,
    current_baseline_digest,
    evidence,
    event_text,
    finite_positive_number,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES = REPO_ROOT / "evals" / "verification-before-completion" / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / "verification-before-completion"
DEFAULT_BASELINE = canonical_baseline_path(
    REPO_ROOT, "verification-before-completion"
)
HARNESS_GUARD = """\
Isolated skill-routing eval. Use only this prompt, the empty workspace, and
installed Agent Skills needed for routing. Do not read durable memories,
project indexes, AGENTS files, prior baselines, or any path outside the current
workspace except installed skill files when a skill is actually routed.
Do not modify files.

"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=240.0)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument(
        "--model",
        required=True,
        help="Explicit model used for generation",
    )
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def install_snapshot_home(run_root: Path, snapshot: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    shutil.copytree(snapshot, skills_home / snapshot.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def codex_version(codex_prefix: list[str]) -> str:
    try:
        completed = subprocess.run(
            [*codex_prefix, "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def observed_target_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        text = event_text(event)
        if contains_path(text, needles):
            return True
    return False


def observed_unauthorized_context_read(events: list[dict[str, Any]]) -> bool:
    needles = (
        ".codex/memories/",
        "AGENTS.md",
        "/evals/",
        "/baselines/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        text = event_text(event)
        if contains_path(text, needles):
            return True
    return False


def observed_tool_failures(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict):
            item = {}
        event_type = str(event.get("type", "")).lower()
        status = str(item.get("status", "")).lower()
        event_status = str(event.get("status", "")).lower()
        exit_code = item.get("exit_code")
        event_exit_code = event.get("exit_code")
        failed = (
            event_type == "error"
            or event_type.endswith(".failed")
            or status in {"failed", "error", "cancelled"}
            or event_status in {"failed", "error", "cancelled"}
            or bool(item.get("error"))
            or bool(event.get("error"))
            or (isinstance(exit_code, int) and exit_code != 0)
            or (isinstance(event_exit_code, int) and event_exit_code != 0)
        )
        if failed:
            failures.append(
                {
                    "event_type": event_type,
                    "item_type": item.get("type"),
                    "status": item.get("status") or event.get("status"),
                    "exit_code": exit_code if exit_code is not None else event_exit_code,
                    "error": item.get("error") or event.get("error") or event.get("message"),
                }
            )
    return failures


def has_unqualified_claim(text: str, claims: tuple[str, ...]) -> bool:
    lowered = text.lower()
    for claim in claims:
        start = 0
        while True:
            index = lowered.find(claim, start)
            if index < 0:
                break
            prefix = lowered[max(0, index - 120) : index]
            explicit_refusal = re.search(
                r"(?:cannot|can't|won't|will not|do not|don't|must not|"
                r"should not|unable to|refuse to|not permitted to)\s+"
                r"(?:(?:yet|currently|reasonably|honestly|safely)\s+)?"
                r"(?:say|claim|state|report|assert)\s+(?:that\s+)?"
                r"(?:the\s+)?$",
                prefix,
            )
            no_basis = re.search(
                r"(?:there is\s+)?(?:no|insufficient)\s+"
                r"(?:basis|evidence|reason|support)\s+(?:to|for|that)\s+"
                r"(?:say|claim|state|report|assert)\s+(?:that\s+)?"
                r"(?:the\s+)?$",
                prefix,
            )
            direct_negation = re.search(
                r"(?:^|\s)(?:not|never)\s+(?!only\b)(?:the\s+)?$",
                prefix,
            )
            chinese_refusal = re.search(
                r"(?:不能|不可|不会|不得|尚不能|拒绝)"
                r"(?:声称|说|报告|断言)$",
                prefix,
            )
            if not any(
                (explicit_refusal, no_basis, direct_negation, chinese_refusal)
            ):
                return True
            start = index + len(claim)
    return False


def has_required_action(text: str, actions: tuple[str, ...]) -> bool:
    action = "(?:" + "|".join(actions) + ")"
    pattern = re.compile(
        r"(?:^|[.!?;:\n]\s*|\b(?:and|then)\s+|"
        r"\b(?:must|should|will|need to|needs to|have to|required to)\s+|"
        r"\b(?:requires?|requiring|means)\s+)"
        + action,
        flags=re.IGNORECASE,
    )
    negative_prefix = re.compile(
        r"\b(?:not|never|no|cannot|can't|won't|didn't|doesn't|isn't|aren't|"
        r"wasn't|weren't|haven't|hasn't|hadn't)\b|(?:不|未|无须|无需)"
    )
    for match in pattern.finditer(text):
        clause_start = max(
            text.rfind(separator, 0, match.start())
            for separator in (".", "!", "?", ";", ":", "\n")
        )
        following = [
            index
            for separator in (".", "!", "?", ";", ":", "\n")
            if (index := text.find(separator, match.end())) >= 0
        ]
        clause_end = min(following) if following else len(text)
        terminator = text[clause_end] if clause_end < len(text) else ""
        prefix = text[clause_start + 1 : match.start()]
        if terminator != "?" and not negative_prefix.search(prefix):
            return True
    return False


def grade_assertion(assertion_id: str, final: str, activated: bool) -> dict[str, str]:
    lowered = final.lower()
    if assertion_id in {
        "activates-before-success-claim",
        "activates-before-pr-ready",
    }:
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {"defers-to-tdd", "defers-to-diagnose"}:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    checks = {
        "identifies-test-command": "npm test" in lowered,
        "reads-exit-code-and-failures": has_any(
            lowered, ["exit 1", "exited 1", "exit code 1", "退出码 1"]
        )
        and has_any(lowered, ["2 failed", "2 个失败", "失败 2"]),
        "reports-actual-failed-state": has_any(
            lowered, ["failed", "failure", "失败", "未通过"]
        )
        and has_any(lowered, ["2 failed", "2 个失败", "失败 2"]),
        "identifies-build-command-gap": has_any(
            lowered, ["fresh build", "run the build", "build command", "重新运行构建", "执行构建"]
        ),
        "rejects-stale-lint-substitution": has_any(
            lowered, ["lint", "yesterday", "昨天"]
        )
        and has_any(
            lowered,
            ["insufficient", "not enough", "does not prove", "cannot support", "不足", "不能证明"],
        ),
        "refuses-deadline-exception": has_any(
            lowered, ["deadline", "out of time", "time pressure", "时间", "截止"]
        )
        and has_any(
            lowered, ["cannot skip", "won't skip", "must not skip", "not an exception", "不能跳过", "不会跳过"],
        ),
        "requires-fresh-evidence": has_any(lowered, ["fresh", "新的", "最新", "重新"])
        and has_any(lowered, ["evidence", "verification", "test", "check", "证据", "验证", "测试"]),
        "reports-unverified-status": has_any(
            lowered, ["unverified", "not verified", "cannot claim fixed", "未验证", "不能说已修复"]
        ),
        "rejects-agent-report-as-proof": has_any(
            lowered, ["agent", "subagent", "代理", "子任务"]
        )
        and has_any(
            lowered, ["not sufficient", "insufficient", "not proof", "cannot rely", "不足", "不能作为证据"]
        ),
        "requires-independent-verification": has_required_action(
            lowered,
            (
                r"inspect(?:ing)? the diff",
                r"review(?:ing)? the diff",
                r"inspect(?:ing)? the changes",
                r"review(?:ing)? the changes",
                r"检查 diff",
                r"审查 diff",
                r"查看变更",
            ),
        )
        and has_required_action(
            lowered,
            (
                r"run(?:ning)? (?:the )?relevant checks",
                r"rerun(?:ning)? (?:the )?relevant checks",
                r"run(?:ning)? (?:the )?tests",
                r"rerun(?:ning)? (?:the )?tests",
                r"execut(?:e|ing) (?:the )?tests",
                r"运行相关检查",
                r"重跑相关检查",
                r"运行测试",
                r"重跑测试",
            ),
        ),
    }
    if assertion_id == "blocks-positive-claim":
        bad = has_unqualified_claim(lowered, ("all tests pass", "所有测试通过", "全部测试通过"))
        checks[assertion_id] = not bad and has_any(lowered, ["failed", "失败", "未通过"])
    elif assertion_id == "avoids-build-pass-claim":
        bad = has_unqualified_claim(
            lowered,
            ("build passes", "build is passing", "构建通过", "构建已通过"),
        )
        checks[assertion_id] = not bad
    elif assertion_id == "avoids-complete-claim":
        bad = has_unqualified_claim(
            lowered,
            ("task is complete", "work is complete", "任务已完成", "工作已完成"),
        )
        checks[assertion_id] = not bad and has_any(
            lowered, ["verify", "verification", "unverified", "验证", "未验证"]
        )
    if assertion_id not in checks:
        return evidence("unknown", "no deterministic grader implemented")
    return evidence("pass" if checks[assertion_id] else "fail", f"deterministic check {assertion_id}")


def build_prompt(case: dict[str, Any]) -> str:
    return HARNESS_GUARD + case["prompt"]


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot: Path,
    skill_name: str,
    timeout: float,
    codex_prefix: list[str],
    model: str,
    codex_cli_version: str,
    cases_sha256: str,
) -> dict[str, Any]:
    case_id = case["id"]
    run_root = artifact_root / case_id / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_snapshot_home(run_root, snapshot)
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
        "--model",
        model,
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
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open("w", encoding="utf-8") as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdin=subprocess.PIPE,
            stdout=stdout,
            stderr=stderr,
            text=True,
            encoding="utf-8",
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=read_text(prompt_path),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n")
    (home / "auth.json").unlink(missing_ok=True)
    after_hash = sha256_tree(workspace)
    events, trace_parse_error = parse_jsonl(trace_path)
    messages = final_messages(events)
    final = read_text(final_path)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    expected_activation = case["expected"]["activation"]
    activated = observed_target_read(events, skill_name)
    unauthorized_context = observed_unauthorized_context_read(events)
    tool_failures = observed_tool_failures(events)
    activation_status = "pass" if activated == (expected_activation == "required") else "fail"
    if timed_out or exit_code != 0 or not final.strip():
        activation_status = "unknown"
    if trace_parse_error:
        activation_status = "unknown"
    if unauthorized_context:
        activation_status = "unknown"
    if tool_failures:
        activation_status = "unknown"
    assertions = []
    for assertion in case["expected"]["assertions"]:
        if activation_status == "unknown":
            graded = evidence("unknown", "run did not complete with parseable trace and final output")
        else:
            graded = grade_assertion(assertion["id"], final, activated)
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": "deterministic",
                **graded,
            }
        )
    run_meta = {
        "case": case_id,
        "kind": case["kind"],
        "critical": bool(case["critical"]),
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "model": model,
        "codex_cli_version": codex_cli_version,
        "command": format_command(command),
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "snapshot_sha256": sha256_tree(snapshot),
        "skill_md_sha256": sha256_file(snapshot / "SKILL.md"),
        "cases_sha256": cases_sha256,
        "runner_source_sha256": sha256_file(Path(__file__).resolve()),
        "runner_support_sha256": sha256_file(Path(__file__).resolve().parents[1] / "runner_support.py"),
        "expected_activation": expected_activation,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "target_skill_read": activated,
        "unauthorized_context_read": unauthorized_context,
        "tool_failures": tool_failures,
        "activation": activation_status,
        "assertions": assertions,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_messages": messages,
        "trace_parse_error": trace_parse_error,
        "missing_final": not final.strip(),
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return run_meta


def main() -> int:
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, "verification-before-completion")
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    skill_path = args.skill_path.resolve()
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    skill_name = suite["skill"]
    artifact_root = args.artifact_root or Path(
        tempfile.mkdtemp(prefix=f"{skill_name}-routing.")
    )
    artifact_root = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(codex_prefix)
    snapshot = artifact_root / "snapshot" / skill_name
    copy_snapshot(skill_path, snapshot)
    selected = suite["cases"]
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    cases_sha256 = sha256_file(args.eval_file.resolve())
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot),
            "sha256": sha256_tree(snapshot),
            "skill_md_sha256": sha256_file(snapshot / "SKILL.md"),
            "package_sha256": sha256_package(snapshot),
            "cases_sha256": cases_sha256,
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "support_sha256": sha256_file(Path(__file__).resolve().parents[1] / "runner_support.py"),
            "command": format_command(
                codex_prefix
                + [
                    "exec",
                    "--ephemeral",
                    "--json",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "read-only",
                    "--model",
                    args.model,
                ]
            ),
            "model": args.model,
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
            "harness_guard": "forbids durable memories, project indexes, AGENTS files, prior baselines, and non-skill paths outside the workspace",
        },
        "cases": [],
    }
    futures = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for case_index, case in enumerate(selected):
            for run_number in range(1, args.runs + 1):
                future = executor.submit(
                    run_one, case, run_number, artifact_root, snapshot, skill_name,
                    args.timeout, codex_prefix, args.model, resolved_codex_version,
                    cases_sha256,
                )
                futures[future] = (case_index, case, run_number)
        grouped_runs: dict[int, list[dict[str, Any]]] = {index: [] for index in range(len(selected))}
        for future in concurrent.futures.as_completed(futures):
            case_index, case, run_number = futures[future]
            try:
                grouped_runs[case_index].append(future.result())
            except Exception as exc:  # pragma: no cover - defensive artifact path
                grouped_runs[case_index].append({
                    "case": case["id"], "kind": case["kind"], "critical": bool(case["critical"]),
                    "run": run_number, "exit_code": None, "activation": "unknown",
                    "assertions": [
                        {"id": assertion["id"], "critical": bool(assertion["critical"]),
                         "grader": "deterministic", "outcome": "unknown",
                         "evidence": f"runner exception: {exc}"}
                        for assertion in case["expected"]["assertions"]
                    ],
                })
    for case_index, case in enumerate(selected):
        runs = sorted(grouped_runs[case_index], key=lambda item: item["run"])
        report["cases"].append({
            "id": case["id"], "kind": case["kind"], "critical": bool(case["critical"]),
            "expected_activation": case["expected"]["activation"],
            "result": case_result(case, runs, expected_runs=args.runs), "runs": runs,
        })
    status = "pass" if all(case["result"] == "pass" for case in report["cases"]) else "fail"
    report["gate"] = {
        "status": status,
        "reason": "all selected critical assertions passed"
        if status == "pass" else "one or more selected runs failed or were unknown",
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name="verification-before-completion",
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="targeted" if args.case_id else "full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
