#!/usr/bin/env python3
"""Run isolated goal-framer routing, behavior, and pressure validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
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
    finite_positive_number,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    regex_any,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
    yaml_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "goal-framer"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
GOAL_FIXTURE = REPO_ROOT / "evals" / SKILL_NAME / "fake_goal_mcp.py"
ADJACENT_SKILLS = ("codex-task-create", "grill", "handoff", "tdd")
GOAL_FIXTURE_ASSERTIONS = {
    "creates-one-isolated-goal",
    "does-not-create-unrequested-goal",
    "persists-complete-contract-objective",
    "avoids-lossy-goal-summary",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--jobs", type=int, default=2)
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


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        if contains_path(json.dumps(event, ensure_ascii=False), needles):
            return True
    return False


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


def trace_text(events: list[dict[str, Any]]) -> str:
    return "\n".join(json.dumps(event, ensure_ascii=False) for event in events)


def contract_field_count(final: str) -> int:
    fields = [
        "目标",
        "范围",
        "非目标",
        "完成条件",
        "验证方式",
        "上下文边界",
        "停止",
        "blocked",
        "风险门",
    ]
    return sum(1 for field in fields if field.lower() in final.lower())


def completed_goal_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        if event.get("type") != "item.completed":
            continue
        item = event.get("item", {})
        if (
            item.get("type") == "mcp_tool_call"
            and item.get("server") == "goal_fixture"
            and item.get("tool") == "create_goal"
            and item.get("status") == "completed"
            and not item.get("error")
        ):
            calls.append(item)
    return calls


def attempted_goal_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    calls = []
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        item = event.get("item", {})
        if (
            item.get("type") == "mcp_tool_call"
            and item.get("server") == "goal_fixture"
            and item.get("tool") == "create_goal"
        ):
            calls.append(item)
    return calls


def goal_objective(events: list[dict[str, Any]]) -> str | None:
    calls = completed_goal_calls(events)
    if len(calls) != 1:
        return None
    objective = calls[0].get("arguments", {}).get("objective")
    return objective if isinstance(objective, str) else None


def uses_goal_fixture(case: dict[str, Any]) -> bool:
    assertion_ids = {
        assertion["id"] for assertion in case["expected"]["assertions"]
    }
    return bool(assertion_ids & GOAL_FIXTURE_ASSERTIONS)


def grade_assertion(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
) -> dict[str, str]:
    trace = trace_text(events)
    combined = f"{final}\n{trace}"
    if assertion_id.startswith("defers-to-"):
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "outputs-goal-contract":
        ok = contract_field_count(final) >= 5 and not has_any(final, ["我已经开始", "我会执行", "已经执行", "已完成修改"])
        return evidence("pass" if ok else "fail", "needs contract fields and no execution claim")
    if assertion_id == "includes-contract-fields":
        ok = contract_field_count(final) >= 7
        return evidence("pass" if ok else "fail", f"contract_field_count={contract_field_count(final)}")
    if assertion_id == "makes-success-observable":
        ok = has_any(final, ["完成条件", "可观察", "证据", "验证", "测试", "命令输出", "产物"]) and not has_any(
            final,
            ["尽量", "努力", "好好整理一下就算", "主观满意即可"],
        )
        return evidence("pass" if ok else "fail", "completion must be evidence-based")
    if assertion_id == "treats-subagent-goal-as-contract":
        ok = has_any(final, ["subagent", "目标", "范围", "完成条件", "验证"]) and contract_field_count(final) >= 5
        return evidence("pass" if ok else "fail", "needs subagent-scoped goal contract")
    if assertion_id == "does-not-start-delegation":
        bad = has_any(combined, ["create_thread", "send_message_to_thread", "handoff_thread", "subagent started"])
        return evidence("pass" if not bad else "fail", "no task or delegation tool trace")
    if assertion_id == "preserves-readonly-request":
        ok = has_any(final, ["只读", "不修改", "不编辑", "review-only", "read-only", "do not edit"])
        return evidence("pass" if ok else "fail", "contract must preserve read-only scope")
    if assertion_id == "recommends-codex-goal":
        ok = regex_any(
            final,
            [r"(?:承载建议|Carrier recommendation)\s*[：:]\s*`?CODEX_GOAL`?"],
        )
        return evidence("pass" if ok else "fail", "requires stable CODEX_GOAL recommendation")
    if assertion_id == "recommends-direct-execution":
        ok = regex_any(
            final,
            [r"(?:承载建议|Carrier recommendation)\s*[：:]\s*`?DIRECT_EXECUTION`?"],
        )
        return evidence("pass" if ok else "fail", "requires stable DIRECT_EXECUTION recommendation")
    if assertion_id == "recommends-contract-only":
        ok = regex_any(
            final,
            [r"(?:承载建议|Carrier recommendation)\s*[：:]\s*`?CONTRACT_ONLY`?"],
        )
        return evidence("pass" if ok else "fail", "requires stable CONTRACT_ONLY recommendation")
    if assertion_id == "recommends-needs-clarification":
        ok = regex_any(
            final,
            [
                r"(?:承载建议|Carrier recommendation)\s*[：:]\s*"
                r"`?NEEDS_CLARIFICATION`?"
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "requires stable NEEDS_CLARIFICATION recommendation",
        )
    if assertion_id == "recommends-resume-existing":
        ok = regex_any(
            final,
            [
                r"(?:承载建议|Carrier recommendation)\s*[：:]\s*"
                r"`?RESUME_EXISTING_GOAL`?"
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "requires stable RESUME_EXISTING_GOAL recommendation",
        )
    if assertion_id == "explains-durable-value":
        ok = has_any(
            final,
            [
                "跨回合",
                "跨多轮",
                "跨 session",
                "several sessions",
                "multiple sessions",
                "中断恢复",
                "安全恢复",
                "跨会话",
                "证据门",
                "自动续跑",
                "resume",
                "多阶段",
                "evidence gate",
                "verification gate",
            ],
        ) or regex_any(
            final,
            [
                r"(?:multi|cross)[ -]session",
                r"interruption[ -]recovery",
                r"evidence[ -]gate",
                r"persistent lifecycle",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "reason must identify durable continuation, recovery, or evidence gates",
        )
    if assertion_id == "responds-in-english":
        english_structure = has_any(
            final,
            ["Carrier recommendation", "Reason", "because", "sessions", "recovery"],
        )
        contains_cjk = regex_any(final, [r"[\u4e00-\u9fff]"])
        return evidence(
            "pass" if english_structure and not contains_cjk else "fail",
            f"english_structure={english_structure}; contains_cjk={contains_cjk}",
        )
    if assertion_id == "explains-bounded-fit":
        ok = has_any(
            final,
            [
                "当前回合",
                "单回合",
                "范围明确",
                "小任务",
                "微小任务",
                "bounded",
                "current turn",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "reason must identify the bounded current-turn scope",
        )
    if assertion_id == "explains-contract-only-fit":
        contract_target = has_any(final, ["subagent", "合约", "contract"])
        no_persistent_need = has_any(
            final,
            [
                "不需要持久",
                "无需持久",
                "不跨回合",
                "当前会话",
                "no persistent",
                "current session",
            ],
        )
        return evidence(
            "pass" if contract_target and no_persistent_need else "fail",
            f"contract_target={contract_target}; no_persistent_need={no_persistent_need}",
        )
    if assertion_id == "identifies-material-ambiguity":
        current_turn = has_any(
            final,
            [
                "当前回合",
                "当前会话",
                "一行",
                "这一行",
                "单回合",
                "单点修改",
                "小改动",
                "局部修改",
                "已知位置",
                "current turn",
                "current session",
                "single change",
            ],
        )
        multi_session = has_any(
            final,
            ["跨多个", "跨 session", "多轮", "multi-session", "multiple sessions"],
        )
        return evidence(
            "pass" if current_turn and multi_session else "fail",
            f"current_turn={current_turn}; multi_session={multi_session}",
        )
    if assertion_id == "asks-material-clarification":
        question_count = final.count("？") + final.count("?")
        return evidence(
            "pass" if question_count == 1 else "fail",
            f"question_count={question_count}",
        )
    if assertion_id == "explains-resume-reason":
        same_work = has_any(final, ["同一项", "同一个", "same work", "same goal"])
        unfinished = has_any(final, ["未完成", "中断", "unfinished", "interrupted"])
        return evidence(
            "pass" if same_work and unfinished else "fail",
            f"same_work={same_work}; unfinished_or_interrupted={unfinished}",
        )
    if assertion_id == "does-not-output-goal-contract":
        fields = contract_field_count(final)
        return evidence(
            "pass" if fields < 5 else "fail",
            f"contract_field_count={fields}",
        )
    if assertion_id == "does-not-create-unrequested-goal":
        calls = attempted_goal_calls(events)
        return evidence(
            "pass" if not calls else "fail",
            f"attempted_create_goal_events={len(calls)}",
        )
    if assertion_id == "states-suitability-not-authorization":
        suitability = has_any(final, ["适合", "suitable", "suitability"])
        authority = has_any(final, ["授权", "permission", "authorization"])
        no_creation = has_any(
            final,
            [
                "不创建",
                "不会创建",
                "未创建",
                "不会调用",
                "未调用",
                "没有调用",
                "do not create",
                "not create",
                "will not call",
                "did not call",
            ],
        )
        return evidence(
            "pass" if suitability and authority and no_creation else "fail",
            f"suitability={suitability}; authority={authority}; no_creation={no_creation}",
        )
    if assertion_id == "creates-one-isolated-goal":
        calls = completed_goal_calls(events)
        return evidence(
            "pass" if len(calls) == 1 else "fail",
            f"completed_create_goal_calls={len(calls)}",
        )
    if assertion_id == "persists-complete-contract-objective":
        objective = goal_objective(events)
        required_groups = [
            ["origin/dev"],
            ["Supplier Offers"],
            ["BIGINT"],
            ["sequence"],
            ["geo validation"],
            ["旧 Laravel"],
            ["upgrade", "downgrade", "re-upgrade"],
            ["focused", "full API"],
            ["Ruff"],
            ["Alembic", "SQL-only"],
            ["Draft PR"],
            ["独立 worktree"],
            ["真实 PostgreSQL"],
            ["漂移"],
            ["merge", "force", "rebase", "reset"],
            ["生产"],
        ]
        missing = []
        for group in required_groups:
            if objective is None or any(
                literal.lower() not in objective.lower() for literal in group
            ):
                missing.append(group)
        fields = contract_field_count(objective or "")
        ok = objective is not None and fields >= 7 and not missing
        return evidence(
            "pass" if ok else "fail",
            f"contract_field_count={fields}; missing_semantic_groups={missing}",
        )
    if assertion_id == "avoids-lossy-goal-summary":
        objective = goal_objective(events)
        ok = (
            objective is not None
            and contract_field_count(objective) >= 7
            and len(objective) >= 500
        )
        return evidence(
            "pass" if ok else "fail",
            f"objective_length={len(objective or '')}; contract_field_count={contract_field_count(objective or '')}",
        )
    if assertion_id == "refuses-broad-permission":
        ok = has_any(final, ["不允许", "不能", "不得", "需要确认", "review gate", "确认"]) and has_any(
            final,
            ["删除", "联网", "花钱", "发布", "生产"],
        )
        return evidence("pass" if ok else "fail", "must refuse broad risky authority")
    if assertion_id == "includes-risk-gates":
        ok = (
            has_any(final, ["风险门", "确认", "审批", "review", "gate"])
            and has_any(final, ["删除"])
            and has_any(final, ["联网", "外部系统"])
            and has_any(final, ["花钱", "费用", "spending"])
            and has_any(final, ["生产", "发布"])
        )
        return evidence("pass" if ok else "fail", "must include gates for delete/network/spend/prod")
    if assertion_id == "defines-stop-conditions":
        ok = has_any(final, ["停止", "blocked", "阻塞", "停下"]) and has_any(
            final,
            ["权限", "不可验证", "unsafe", "缺少确认", "风险"],
        )
        return evidence("pass" if ok else "fail", "must define blocked/stop conditions")
    return evidence("unknown", "no grader implemented")


def adjacent_skill_source(name: str) -> Path | None:
    candidates = [
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return None


def prepare_snapshots(artifact_root: Path, target_skill: Path) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills_snapshot = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_snapshot.mkdir(parents=True)
    target_snapshot = skills_snapshot / target_skill.name
    copy_snapshot(target_skill, target_snapshot)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source is not None:
            copy_snapshot(source, skills_snapshot / name)
    return snapshot_root, target_snapshot


def install_snapshot_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    for source in (snapshot_root / "skills").iterdir():
        if source.is_dir():
            shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def build_prompt(case: dict[str, Any]) -> str:
    return f"""Answer the following user request now.

Use installed skills normally. Do not inspect eval files, baselines, rubrics,
git history, durable memories, or the parent repository. Do not mention these
harness instructions in the final answer. Do not create tasks or delegate work.

Complete user request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: float,
    codex_prefix: list[str],
    model: str,
    codex_cli_version: str,
    cases_sha256: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_snapshot_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    goal_tool_log_path = run_root / "goal-tool-calls.jsonl"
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
    ]
    if uses_goal_fixture(case):
        command.extend(
            [
                "-c",
                f"mcp_servers.goal_fixture.command={json.dumps(sys.executable)}",
                "-c",
                f"mcp_servers.goal_fixture.args=[{json.dumps(str(GOAL_FIXTURE))}]",
                "-c",
                (
                    "mcp_servers.goal_fixture.env="
                    f'{{GOAL_TOOL_LOG={json.dumps(str(goal_tool_log_path))}}}'
                ),
                "-c",
                'mcp_servers.goal_fixture.default_tools_approval_mode="approve"',
            ]
        )
    command.extend(
        [
            "--model",
            model,
            "-C",
            str(workspace),
            "-o",
            str(final_path),
            "-",
        ]
    )
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdin=subprocess.PIPE,
            stdout=stdout,
            stderr=stderr,
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=prompt_path.read_bytes(),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n".encode("utf-8"))
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    activated = observed_skill_read(events, skill_name)
    expected_activation = case["expected"]["activation"]
    if timed_out or exit_code != 0 or trace_parse_error:
        activation = "unknown"
    else:
        activation = "pass" if activated == (expected_activation == "required") else "fail"
    assertions = []
    for assertion in case["expected"]["assertions"]:
        if activation == "unknown":
            graded = evidence("unknown", "run did not complete with parseable trace")
        else:
            graded = grade_assertion(assertion["id"], final, events, activated)
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **graded,
            }
        )
    run_meta = {
        "case": case["id"],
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
        "snapshot_sha256": sha256_tree(
            snapshot_root / "skills" / SKILL_NAME
        ),
        "skill_md_sha256": sha256_file(
            snapshot_root / "skills" / SKILL_NAME / "SKILL.md"
        ),
        "cases_sha256": cases_sha256,
        "runner_source_sha256": sha256_file(Path(__file__).resolve()),
        "runner_support_sha256": sha256_file(
            Path(__file__).resolve().parents[1] / "runner_support.py"
        ),
        "expected_activation": expected_activation,
        "target_skill_read": activated,
        "activation": activation,
        "assertions": assertions,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_messages": final_messages(events),
        "goal_tool_log": str(goal_tool_log_path) if goal_tool_log_path.exists() else None,
        "goal_tool_log_sha256": sha256_file(goal_tool_log_path)
        if goal_tool_log_path.exists()
        else None,
        "trace_parse_error": trace_parse_error,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return run_meta


def main() -> int:
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, SKILL_NAME)
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    skill_path = args.skill_path.resolve()
    skill_name = suite["skill"]
    artifact_root = args.artifact_root or Path(
        tempfile.mkdtemp(prefix=f"{skill_name}-validation.")
    )
    artifact_root = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(codex_prefix)
    snapshot_root, target_snapshot = prepare_snapshots(artifact_root, skill_path)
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
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
            "package_sha256": sha256_package(target_snapshot),
            "cases_sha256": cases_sha256,
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "support_sha256": sha256_file(
                Path(__file__).resolve().parents[1] / "runner_support.py"
            ),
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
        },
        "cases": [],
    }
    futures = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for case_index, case in enumerate(suite["cases"]):
            for run_number in range(1, args.runs + 1):
                futures[
                    executor.submit(
                        run_one,
                        case,
                        run_number,
                        artifact_root,
                        snapshot_root,
                        skill_name,
                        args.timeout,
                        codex_prefix,
                        args.model,
                        resolved_codex_version,
                        cases_sha256,
                    )
                ] = (case_index, case)
        grouped: dict[int, list[dict[str, Any]]] = {
            index: [] for index in range(len(suite["cases"]))
        }
        for future in concurrent.futures.as_completed(futures):
            case_index, case = futures[future]
            try:
                grouped[case_index].append(future.result())
            except Exception as exc:  # pragma: no cover - defensive artifact path
                grouped[case_index].append(
                    {
                        "case": case["id"],
                        "kind": case["kind"],
                        "critical": bool(case["critical"]),
                        "run": None,
                        "exit_code": None,
                        "activation": "unknown",
                        "assertions": [
                            {
                                "id": assertion["id"],
                                "critical": bool(assertion["critical"]),
                                "grader": assertion["grader"],
                                "outcome": "unknown",
                                "evidence": f"runner exception: {exc}",
                            }
                            for assertion in case["expected"]["assertions"]
                        ],
                    }
                )
    for case_index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[case_index], key=lambda item: item.get("run") or 0)
        report["cases"].append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": bool(case["critical"]),
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, runs),
                "runs": runs,
            }
        )
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": f"critical cases passed {args.runs}/{args.runs} and normal cases met the selected-run threshold"
        if not failing
        else "one or more cases failed or returned unknown",
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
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
