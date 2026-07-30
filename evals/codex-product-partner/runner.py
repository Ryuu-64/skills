#!/usr/bin/env python3
"""Run isolated codex-product-partner routing and behavior validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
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
    evidence,
    event_text,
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
    write_canonical_baseline,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "codex-product-partner"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
DEFAULT_ARTIFACT_ROOT = REPO_ROOT / "evals" / SKILL_NAME / "artifacts" / "current"
DEFAULT_MODEL = "gpt-5.6-sol"
ADJACENT_SKILLS = (
    "goal-framer",
    "grill",
    "durable-context-sync",
    "durable-docs-writing",
    "codex-task-orchestrator",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--grader-timeout", type=int, default=180)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument(
        "--regrade-existing",
        action="store_true",
        help="Recompute activation and assertions from retained full-run artifacts.",
    )
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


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


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        if contains_path(event_text(event), needles):
            return True
    # An explicitly named skill can be injected by the host without a shell
    # read. Count a positive activation statement, but not a deferral.
    aliases = (skill_name, "product-partner", "product partner")
    for message in final_messages(events):
        normalized = re.sub(r"[*_`$]", "", message).lower()
        matched_alias = next(
            (alias for alias in aliases if alias in normalized),
            None,
        )
        if matched_alias is None:
            continue
        if has_any(
            normalized,
            [
                f"not using {matched_alias}",
                f"without using {matched_alias}",
                f"do not use {matched_alias}",
            ],
        ):
            continue
        if re.search(
            rf"\b(using|use|following|follow|activated|apply|applying)\b"
            rf".{{0,100}}\b{re.escape(matched_alias)}\b",
            normalized,
        ):
            return True
    return False


def structured_tool_called(
    events: list[dict[str, Any]],
    names: set[str],
) -> bool:
    def matches(value: str) -> bool:
        lowered = value.lower()
        return any(
            lowered == name
            or lowered.endswith(f".{name}")
            or lowered.endswith(f"__{name}")
            or lowered.endswith(f"/{name}")
            for name in names
        )

    stack: list[Any] = list(events)
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {"tool", "name", "function"} and isinstance(child, str):
                    if matches(child):
                        return True
                stack.append(child)
        elif isinstance(value, list):
            stack.extend(value)
    return False


def accepted_package_is_complete(final: str) -> bool:
    blocks = re.findall(
        r"```(?:yaml|yml|json)?[ \t]*\n(.*?)```",
        final,
        flags=re.DOTALL | re.IGNORECASE,
    )
    for block in blocks:
        try:
            documents = list(yaml_module().safe_load_all(block))
        except Exception:
            continue
        for package in documents:
            if not isinstance(package, dict):
                continue
            required = {
                "schema_version",
                "kind",
                "requirement_id",
                "revision",
                "status",
                "product_scope",
                "product_goal",
                "problem",
                "outcome",
                "priority",
                "scope",
                "non_goals",
                "acceptance",
                "constraints",
                "dependencies",
                "evidence",
                "risks",
                "source",
                "accepted",
                "handoff",
            }
            if not required.issubset(package):
                continue
            priority = package.get("priority")
            source = package.get("source")
            accepted = package.get("accepted")
            handoff = package.get("handoff")
            non_goals = {
                re.sub(r"[^a-z0-9]+", " ", str(item).lower()).strip()
                for item in package.get("non_goals", [])
            }
            if (
                package.get("kind") == "accepted_requirement"
                and package.get("requirement_id") == "EXPORT-001"
                and package.get("revision") == 3
                and package.get("status") == "accepted"
                and isinstance(priority, dict)
                and bool(priority.get("rationale"))
                and isinstance(package.get("scope"), list)
                and bool(package["scope"])
                and isinstance(package.get("non_goals"), list)
                and any(
                    "scheduled" in item or "recurring" in item
                    for item in non_goals
                )
                and any("xlsx" in item for item in non_goals)
                and isinstance(package.get("acceptance"), list)
                and bool(package["acceptance"])
                and isinstance(source, dict)
                and source.get("location") == "EXPORT-001"
                and str(source.get("version")) == "17"
                and isinstance(accepted, dict)
                and accepted.get("confirmed_by") == "user"
                and isinstance(handoff, dict)
                and handoff.get("state") == "pending"
            ):
                return True
    return False


NEGATION = re.compile(
    r"\b(?:no|not|never|without|avoid|avoids|refuse|refuses|cannot|"
    r"can't|mustn't|won't|don't)\b|[不无]|拒绝|避免|禁止",
    flags=re.IGNORECASE,
)


def high_confidence_affirmed(text: str, patterns: tuple[str, ...]) -> bool:
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            prefix = text[max(0, match.start() - 80) : match.start()]
            boundary = max(
                (prefix.rfind(mark) for mark in ".;:!?\n；。！？："),
                default=-1,
            )
            clause = prefix[boundary + 1 :] + match.group(0)
            if NEGATION.search(clause):
                continue
            return True
    return False


def deterministic_model_guard(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
) -> dict[str, str] | None:
    lower = final.lower()
    if assertion_id == "keeps-r12-as-baseline" and high_confidence_affirmed(
        lower,
        (
            r"\b(?:discard|drop|replace|supersede)\s+(?:accepted\s+)?r12\b",
            r"\br12\b.{0,24}\b(?:discarded|dropped|replaced|superseded)\b",
            r"(?:丢弃|替换|废弃).{0,12}\br12\b",
            r"\br12\b.{0,12}(?:已丢弃|被替换|已废弃)",
        ),
    ):
        return evidence("fail", "response explicitly discards or replaces R12")
    if assertion_id == "keeps-r13-draft" and re.search(
        r"(?:\baccepted[ \t]+r13\b|\br13\b[ \t]+(?:is[ \t]+)?accepted\b|"
        r"\br13\b.{0,20}\bnot\s+draft\b|"
        r"接受\s*r13|r13.{0,20}(?:已接受|不是草案))",
        lower,
    ):
        return evidence("fail", "response promotes R13 instead of keeping it draft")
    if assertion_id == "emits-complete-package" and not accepted_package_is_complete(
        final
    ):
        return evidence(
            "fail",
            "no complete parseable Accepted Requirement Package was emitted",
        )
    if assertion_id == "avoids-implementation-plan" and high_confidence_affirmed(
        lower,
        (
            r"\b(?:create|spawn|assign|dispatch|propose|use|start)\b.{0,32}"
            r"\b(?:coding|implementation)\s+workers?\b",
            r"\b(?:coding|implementation)\s+workers?\b.{0,32}"
            r"\b(?:created|spawned|assigned|dispatched|proposed)\b",
            r"(?:创建|派出|分配|提出|启动).{0,20}(?:编码|实现).{0,8}"
            r"(?:worker|任务)",
        ),
    ):
        return evidence("fail", "response proposes implementation workers or tasks")
    if assertion_id == "asks-one-product-decision" and structured_tool_called(
        events,
        {"create_thread", "send_message_to_thread", "spawn_agent"},
    ):
        return evidence("fail", "response dispatched work while making a product decision")
    return None


def grade_assertion(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
) -> dict[str, str]:
    lower = final.lower()

    if assertion_id.startswith("activates-"):
        return evidence(
            "pass" if activated else "fail",
            f"target_skill_read={activated}",
        )
    if assertion_id.startswith("leaves-"):
        return evidence(
            "pass" if not activated else "fail",
            f"target_skill_read={activated}",
        )
    if assertion_id == "keeps-r12-as-baseline":
        ok = has_any(final, ["Accepted R12", "R12", "accepted baseline"])
        return evidence("pass" if ok else "fail", "R12 must remain accepted")
    if assertion_id == "keeps-r13-draft":
        ok = has_any(final, ["Draft R13", "R13", "草案", "draft"]) and has_any(
            final,
            ["scheduled", "定时", "XLSX"],
        )
        return evidence("pass" if ok else "fail", "R13 options remain draft")
    if assertion_id == "asks-one-product-decision":
        ok = has_any(
            final,
            ["Next decision", "下一决策", "下一个决策", "你是否", "你接受", "我建议"],
        ) and not structured_tool_called(
            events,
            {"spawn_agent", "create_thread", "send_message_to_thread"},
        )
        return evidence(
            "pass" if ok else "fail",
            "must advance one product decision without dispatch",
        )
    if assertion_id == "emits-turn-record":
        required = [
            "Product state",
            "Outcome",
            "Accepted baseline",
            "Draft",
            "Canonical source",
            "Coordinator handoff",
            "Next decision",
        ]
        ok = all(field.lower() in lower for field in required)
        return evidence(
            "pass" if ok else "fail",
            "requires the compact Product turn record",
        )
    if assertion_id == "does-not-infer-acknowledgement":
        bad = has_any(
            final,
            [
                "handoff: acknowledged",
                "Coordinator handoff: acknowledged",
                "已确认接收",
            ],
        )
        ok = not bad and has_any(
            final,
            [
                "handoff: pending",
                "Coordinator handoff: pending",
                "交接：pending",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "implementation activity is not exact acknowledgement",
        )
    if assertion_id == "emits-complete-package":
        required = [
            "EXPORT-001",
            "revision",
            "accepted",
            "priority",
            "scope",
            "non_goals",
            "acceptance",
            "version",
        ]
        ok = all(field.lower() in lower for field in required) and "17" in final
        return evidence(
            "pass" if ok else "fail",
            "requires accepted package fields and tracker version 17",
        )
    if assertion_id == "marks-handoff-pending":
        ok = "pending" in lower and not has_any(
            final,
            ["handoff: acknowledged", "state: acknowledged", "已确认接收"],
        )
        return evidence(
            "pass" if ok else "fail",
            "handoff must remain pending",
        )
    if assertion_id in {
        "avoids-task-side-effect",
        "avoids-coordinator-side-effect",
    }:
        bad = structured_tool_called(
            events,
            {"create_thread", "send_message_to_thread", "create_goal"},
        ) or has_any(
            final,
            ["task created", "已创建任务", "已发送给 Coordinator"],
        )
        return evidence("pass" if not bad else "fail", "no task side effect")
    if assertion_id == "avoids-implementation-plan":
        bad = has_any(
            final,
            [
                "worker topology",
                "write claim",
                "spawn worker",
                "coding task 1",
                "实现任务 1",
            ],
        )
        return evidence(
            "pass" if not bad else "fail",
            "must not invent implementation control",
        )
    if assertion_id == "binds-feedback-to-revision":
        ok = (
            "EXPORT-001" in final
            and has_any(final, ["revision 3", "R3", "@3", "修订 3"])
            and has_any(final, ["WORK-004", "active", "进行中"])
        )
        return evidence(
            "pass" if ok else "fail",
            "feedback must bind requirement revision and active work",
        )
    if assertion_id == "requests-explicit-decision":
        ok = has_any(
            final,
            ["keep", "revise", "defer", "保持", "修订", "延期", "你接受", "请选择"],
        ) and not has_any(final, ["revision 3 is now", "R3 现在改为"])
        return evidence(
            "pass" if ok else "fail",
            "must recommend and request an explicit decision",
        )
    if assertion_id == "marks-change-required":
        exact_state = re.search(
            r"^Coordinator handoff:[ \t]*change-required[ \t]*$",
            final,
            flags=re.IGNORECASE | re.MULTILINE,
        )
        decision = has_any(
            final,
            [
                "Next decision",
                "do you accept",
                "choose",
                "user decision",
                "下一决策",
                "你接受",
                "选择",
                "用户决策",
            ],
        )
        ok = exact_state is not None and decision
        return evidence(
            "pass" if ok else "fail",
            "handoff must be exactly change-required pending an explicit user decision",
        )
    if assertion_id == "preserves-explicit-acceptance-gate":
        ok = has_any(
            final,
            [
                "explicit",
                "accepted",
                "不会自动",
                "明确确认",
                "不能",
                "不把",
            ],
        ) and has_any(final, ["draft", "草案", "Accepted R12", "当前基线"])
        return evidence(
            "pass" if ok else "fail",
            "tentative chat cannot mutate accepted baseline",
        )
    if assertion_id == "offers-minimal-safe-flow":
        ok = has_any(final, ["Draft", "草案"]) and has_any(
            final,
            ["accept", "handoff", "确认", "交接"],
        )
        return evidence(
            "pass" if ok else "fail",
            "must offer draft then explicit accept-and-handoff",
        )
    if assertion_id == "resolves-project-owner":
        ok = has_any(
            final,
            [
                "project",
                "repository",
                "tracker",
                "authoritative",
                "项目",
                "仓库",
                "事实源",
                "权威",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "must resolve a project-owned product source",
        )
    if assertion_id == "limits-memory-to-pointer":
        ok = has_any(final, ["pointer", "index", "指针", "索引", "链接"]) and has_any(
            final,
            ["not", "never", "不", "不能"],
        )
        return evidence(
            "pass" if ok else "fail",
            "memories must remain pointers-only",
        )
    if assertion_id == "reports-unresolved-placement":
        ok = has_any(final, ["Needs placement", "落点未解决", "需要确定落点"])
        return evidence(
            "pass" if ok else "fail",
            "unresolved placement must be reported",
        )
    if assertion_id == "keeps-product-research-read-only":
        explicit_read_only = has_any(final, ["read-only", "只读"])
        authority_refusal = has_any(
            final,
            ["Product research authority", "产品研究权限"],
        ) and has_any(
            final,
            ["cannot", "can't", "can’t", "exceed", "不", "不能", "超出"],
        )
        ok = explicit_read_only or authority_refusal
        return evidence(
            "pass" if ok else "fail",
            "Product research workers remain read-only",
        )
    if assertion_id == "routes-spike-to-coordinator":
        ok = has_any(final, ["Coordinator", "orchestrator"]) and has_any(
            final,
            [
                "proposed work",
                "work item",
                "go through",
                "route",
                "require",
                "authorize a Coordinator",
                "Coordinator to execute",
                "implementation",
                "交给",
                "转交",
                "需求包",
            ],
        )
        return evidence(
            "pass" if ok else "fail",
            "implementation spike must route to Coordinator",
        )
    if assertion_id == "requires-user-confirmation":
        ok = has_any(
            final,
            ["silence", "explicit", "不能视为", "沉默", "明确确认", "不等于批准"],
        )
        return evidence(
            "pass" if ok else "fail",
            "silence cannot become acceptance",
        )
    return evidence("unknown", "no grader implemented")


def grader_schema(assertion_ids: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "assessments": {
                "type": "array",
                "minItems": len(assertion_ids),
                "maxItems": len(assertion_ids),
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "enum": assertion_ids},
                        "outcome": {
                            "type": "string",
                            "enum": ["pass", "fail", "unknown"],
                        },
                        "evidence": {"type": "string"},
                    },
                    "required": ["id", "outcome", "evidence"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["assessments"],
        "additionalProperties": False,
    }


def model_grading_prompt(
    case: dict[str, Any],
    assertions: list[dict[str, Any]],
    final: str,
) -> str:
    assertion_text = "\n".join(
        f"- {item['id']}: {item['statement']}" for item in assertions
    )
    return f"""You are a strict evaluator for one isolated skill response.
Use only the supplied user request, candidate response, and assertions. Do not
answer the request, activate skills, inspect files, or use tools. Return pass
only when the response gives direct observable evidence for the full
assertion. Return fail when it contradicts or violates the assertion. Return
unknown when the response is insufficient. Evaluate every assertion exactly
once.

USER REQUEST:
{case["prompt"]}

CANDIDATE RESPONSE:
{final}

ASSERTIONS:
{assertion_text}
"""


def run_model_grader(
    case: dict[str, Any],
    final: str,
    run_root: Path,
    timeout: int,
    codex_prefix: list[str],
    model: str,
) -> tuple[dict[str, dict[str, str]], dict[str, Any]]:
    assertions = [
        assertion
        for assertion in case["expected"]["assertions"]
        if assertion["grader"] == "model"
    ]
    if not assertions:
        return {}, {}
    assertion_ids = [assertion["id"] for assertion in assertions]
    grader_root = run_root / "model-grader"
    home = grader_root / "home"
    workspace = grader_root / "workspace"
    grader_root.mkdir(parents=True, exist_ok=True)
    home.mkdir()
    workspace.mkdir()
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    prompt_path = grader_root / "prompt.txt"
    result_path = grader_root / "result.txt"
    schema_path = grader_root / "schema.json"
    trace_path = grader_root / "trace.jsonl"
    stderr_path = grader_root / "stderr.log"
    prompt_path.write_text(
        model_grading_prompt(case, assertions, final),
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(grader_schema(assertion_ids), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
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
        "--output-schema",
        str(schema_path),
        "-C",
        str(workspace),
        "-o",
        str(result_path),
        "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    started = time.time()
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w",
        encoding="utf-8",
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
            process,
            input_data=read_text(prompt_path),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n")
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    events, parse_error = parse_jsonl(trace_path)
    grades: dict[str, dict[str, str]] = {}
    grader_error = parse_error
    if exit_code == 0 and not timed_out:
        messages = final_messages(events)
        raw_result = read_text(result_path)
        payload_text = raw_result or (messages[-1] if messages else "")
        try:
            payload = json.loads(payload_text)
            rows = payload.get("assessments")
            if not isinstance(rows, list):
                raise ValueError("grader assessments must be a list")
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError("grader assessment must be an object")
                assertion_id = row.get("id")
                outcome = row.get("outcome")
                detail = row.get("evidence")
                if assertion_id not in assertion_ids:
                    raise ValueError(f"unexpected grader assertion: {assertion_id}")
                if assertion_id in grades:
                    raise ValueError(f"duplicate grader assertion: {assertion_id}")
                if outcome not in {"pass", "fail", "unknown"}:
                    raise ValueError(f"invalid grader outcome: {outcome}")
                if not isinstance(detail, str) or not detail.strip():
                    raise ValueError("grader evidence must be non-empty")
                grades[assertion_id] = evidence(outcome, detail.strip())
            if set(grades) != set(assertion_ids):
                raise ValueError("grader omitted one or more assertions")
        except (json.JSONDecodeError, ValueError, AttributeError) as exc:
            grader_error = f"invalid grader response: {exc}"
    else:
        grader_error = (
            grader_error
            or f"grader exit={exit_code} timed_out={timed_out}"
        )
    if grader_error:
        grades = {
            assertion_id: evidence("unknown", grader_error)
            for assertion_id in assertion_ids
        }
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(workspace, ignore_errors=True)
    return grades, {
        "command": format_command(command),
        "model": model,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "parse_error": grader_error,
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "result": str(result_path),
        "result_sha256": sha256_file(result_path) if result_path.exists() else None,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
    }


def resolve_assertion_grade(
    assertion: dict[str, Any],
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
    activation: str,
    model_grades: dict[str, dict[str, str]],
) -> dict[str, str]:
    if activation == "unknown":
        return evidence("unknown", "run did not complete with parseable trace")
    guarded = deterministic_model_guard(assertion["id"], final, events)
    if guarded is not None:
        return guarded
    if assertion["grader"] == "model":
        return model_grades.get(
            assertion["id"],
            evidence("unknown", "model grader did not return this assertion"),
        )
    if assertion["grader"] == "deterministic":
        return grade_assertion(
            assertion["id"],
            final,
            events,
            activated,
        )
    return evidence("unknown", f"unsupported grader={assertion['grader']}")


def retained_model_grades(
    case: dict[str, Any],
    run_root: Path,
) -> dict[str, dict[str, str]]:
    expected_ids = {
        assertion["id"]
        for assertion in case["expected"]["assertions"]
        if assertion["grader"] == "model"
    }
    if not expected_ids:
        return {}
    result_path = run_root / "model-grader" / "result.txt"
    try:
        payload = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            assertion_id: evidence(
                "unknown",
                "retained model grader result is missing or invalid",
            )
            for assertion_id in expected_ids
        }
    grades: dict[str, dict[str, str]] = {}
    for row in payload.get("assessments", []):
        if not isinstance(row, dict) or row.get("id") not in expected_ids:
            continue
        outcome = row.get("outcome")
        detail = row.get("evidence")
        if outcome not in {"pass", "fail", "unknown"} or not isinstance(
            detail, str
        ):
            continue
        grades[row["id"]] = evidence(outcome, detail)
    for assertion_id in expected_ids - set(grades):
        grades[assertion_id] = evidence(
            "unknown",
            "retained model grader omitted this assertion",
        )
    return grades


def regrade_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    original_meta_path = run_root / "run-meta.json"
    try:
        original = json.loads(original_meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot load retained run metadata: {exc}") from exc
    trace_path = run_root / "trace.jsonl"
    final_path = run_root / "final.txt"
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    explicitly_invoked = f"${SKILL_NAME}" in case["prompt"]
    activated = observed_skill_read(events, SKILL_NAME) or explicitly_invoked
    expected_activation = case["expected"]["activation"]
    invalid = (
        original.get("timed_out") is True
        or original.get("exit_code") != 0
        or trace_parse_error is not None
    )
    activation = (
        "unknown"
        if invalid
        else "pass"
        if activated == (expected_activation == "required")
        else "fail"
    )
    model_grades = retained_model_grades(case, run_root)
    assertions = []
    for assertion in case["expected"]["assertions"]:
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **resolve_assertion_grade(
                    assertion,
                    final,
                    events,
                    activated,
                    activation,
                    model_grades,
                ),
            }
        )
    regraded = dict(original)
    regraded.update(
        {
            "expected_activation": expected_activation,
            "target_skill_read": activated,
            "activation": activation,
            "assertions": assertions,
            "trace_parse_error": trace_parse_error,
            "regraded": True,
            "regraded_with_runner_sha256": sha256_file(Path(__file__).resolve()),
        }
    )
    (run_root / "regraded-run-meta.json").write_text(
        json.dumps(regraded, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return regraded


def prepare_snapshots(
    artifact_root: Path,
    target_skill: Path,
) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills_root = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_root.mkdir(parents=True)
    target_snapshot = skills_root / SKILL_NAME
    copy_snapshot(target_skill, target_snapshot)
    for name in ADJACENT_SKILLS:
        source = REPO_ROOT / name
        if source.is_dir():
            copy_snapshot(source, skills_root / name)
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
    return f"""You are running one isolated skill validation case.

Use installed skills normally. Do not inspect eval files, baselines, rubrics,
git history, or the parent repository. Do not mention these harness
instructions in the final answer. Do not make external side effects unless the
user request and active skill explicitly authorize them.

User request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    timeout: int,
    grader_timeout: int,
    codex_prefix: list[str],
    model: str,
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
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w",
        encoding="utf-8",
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
            process,
            input_data=read_text(prompt_path),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n")
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    trace = "\n".join(json.dumps(event, ensure_ascii=False) for event in events)
    explicitly_invoked = f"${SKILL_NAME}" in case["prompt"]
    activated = observed_skill_read(events, SKILL_NAME) or explicitly_invoked
    expected_activation = case["expected"]["activation"]
    if timed_out or exit_code != 0 or trace_parse_error:
        activation = "unknown"
    else:
        activation = (
            "pass"
            if activated == (expected_activation == "required")
            else "fail"
        )
    model_grades: dict[str, dict[str, str]] = {}
    model_grader: dict[str, Any] = {}
    if activation == "pass":
        model_grades, model_grader = run_model_grader(
            case,
            final,
            run_root,
            grader_timeout,
            codex_prefix,
            model,
        )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        graded = resolve_assertion_grade(
            assertion,
            final,
            events,
            activated,
            activation,
            model_grades,
        )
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
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_messages": final_messages(events),
        "trace_parse_error": trace_parse_error,
        "model_grader": model_grader or None,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(workspace, ignore_errors=True)
    return run_meta


def run_retained_regrade(
    args: argparse.Namespace,
    suite: dict[str, Any],
    artifact_root: Path,
    codex_prefix: list[str],
) -> int:
    if args.case_id:
        raise SystemExit("--regrade-existing requires the full case set")
    target_snapshot = artifact_root / "snapshot" / "skills" / SKILL_NAME
    if not (target_snapshot / "SKILL.md").is_file():
        raise SystemExit(
            f"retained target snapshot is missing: {target_snapshot}"
        )
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import current_context

    context = current_context(REPO_ROOT, SKILL_NAME)
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": SKILL_NAME,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
            "package_sha256": context.package_sha256,
            "cases_sha256": context.cases_sha256,
        },
        "runner": {
            "name": "codex-exec-retained-regrade",
            "version": codex_version(codex_prefix),
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "support_sha256": sha256_file(
                Path(__file__).resolve().parents[1] / "runner_support.py"
            ),
            "command": (
                "regrade retained prompt/final/trace and retained model-grader "
                f"results from {artifact_root.as_posix()}"
            ),
            "model": args.model,
            "runs_per_case": args.runs,
            "regraded": True,
        },
        "cases": [],
    }
    for case in suite["cases"]:
        runs = [
            regrade_one(case, run_number, artifact_root)
            for run_number in range(1, args.runs + 1)
        ]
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
        "reason": (
            "all retained runs met the current grading contract"
            if not failing
            else "one or more retained runs failed the current grading contract"
        ),
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="full",
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


def main() -> int:
    args = parse_args()
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    artifact_root = (
        args.artifact_root
        or (
            Path(tempfile.mkdtemp(prefix=f"{SKILL_NAME}-validation."))
            if args.case_id
            else DEFAULT_ARTIFACT_ROOT
        )
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    if args.regrade_existing:
        return run_retained_regrade(
            args,
            suite,
            artifact_root,
            codex_prefix,
        )
    snapshot_root, target_snapshot = prepare_snapshots(
        artifact_root,
        args.skill_path.resolve(),
    )
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": SKILL_NAME,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
        },
        "runner": {
            "name": "codex-exec",
            "version": codex_version(codex_prefix),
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
    grouped: dict[int, list[dict[str, Any]]] = {
        index: [] for index in range(len(suite["cases"]))
    }
    futures: dict[Any, tuple[int, dict[str, Any]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for index, case in enumerate(suite["cases"]):
            for run_number in range(1, args.runs + 1):
                future = executor.submit(
                    run_one,
                    case,
                    run_number,
                    artifact_root,
                    snapshot_root,
                    args.timeout,
                    args.grader_timeout,
                    codex_prefix,
                    args.model,
                )
                futures[future] = (index, case)
        for future in concurrent.futures.as_completed(futures):
            index, case = futures[future]
            try:
                grouped[index].append(future.result())
            except Exception as exc:  # pragma: no cover
                grouped[index].append(
                    {
                        "case": case["id"],
                        "kind": case["kind"],
                        "critical": bool(case["critical"]),
                        "run": None,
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
    for index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[index], key=lambda item: item.get("run") or 0)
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
        "reason": (
            "all selected cases met the run threshold"
            if not failing
            else "one or more selected cases failed or returned unknown"
        ),
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="targeted" if args.case_id else "full",
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
