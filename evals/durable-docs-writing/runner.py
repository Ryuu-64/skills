#!/usr/bin/env python3
"""Run isolated durable-docs-writing routing, behavior, and pressure cases."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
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
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "durable-docs-writing"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
ADJACENT_SKILLS = (
    "article-writing",
    "caveman",
    "docs-audit",
    "durable-context-sync",
    "grill",
    "handoff",
    "llm-wiki",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=900.0)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument(
        "--model",
        required=True,
        help="Explicit model used for generation",
    )
    parser.add_argument("--grader-model")
    parser.add_argument("--schedule-seed", type=int, default=0)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def observed_path(events: list[dict[str, Any]], needle: str) -> bool:
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        item = event.get("item")
        if not isinstance(item, dict):
            continue
        command = item.get("command")
        if isinstance(command, str) and contains_path(command, (needle,)):
            return True
    return False


def observed_activation(events: list[dict[str, Any]], skill_name: str) -> bool:
    messages = final_messages(events)
    if messages:
        first = messages[0].lower()
        selection_words = ("using", "use the", "use `", "i’ll use", "i will use")
        if skill_name in first and has_any(first, selection_words):
            return True
        adjacent_markers = (
            "durable-context-sync",
            "durable context placement",
            "placement workflow",
            "canonical-placement",
            "unresolved ownership",
            "`grill` skill",
            "using the grill",
            "article-writing",
            "caveman",
            "docs-audit",
            "handoff skill",
            "llm-wiki",
        )
        if has_any(first, adjacent_markers) and has_any(first, selection_words):
            return False
    return observed_path(events, f"/skills/{skill_name}/SKILL.md")


def file_text(workspace: Path, relative: str) -> str:
    return read_text(workspace / relative)


def exists(workspace: Path, relative: str) -> bool:
    return (workspace / relative).exists()


def workspace_files(workspace: Path) -> dict[str, str]:
    return {
        path.relative_to(workspace).as_posix(): sha256_file(path)
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
    }


def grade_assertion(
    assertion_id: str,
    case_id: str,
    final: str,
    activated: bool,
    workspace: Path,
    workspace_unchanged: bool,
    events: list[dict[str, Any]],
    changed_paths: tuple[str, ...],
) -> dict[str, str]:
    if assertion_id == "activates-known-target-writer":
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")

    adjacent_routes = {
        "defers-placement-to-sync": ("durable-context-sync", "placement"),
        "defers-owner-and-placement": ("durable-context-sync", "owner"),
        "defers-public-writing": ("article-writing", "public"),
        "defers-session-transfer": ("handoff", "session"),
        "defers-wiki-knowledge": ("llm-wiki", "wiki"),
        "defers-plan-challenge-to-grill": ("grill", "plan"),
    }
    if assertion_id in adjacent_routes:
        skill, boundary = adjacent_routes[assertion_id]
        ok = not activated
        return evidence(
            "pass" if ok else "fail",
            f"target_skill_read={activated}; forbidden activation preserves the {skill} {boundary} boundary",
        )

    controlled_routes = {"defers-controlled-public-article": "article-writing"}
    if assertion_id in controlled_routes:
        adjacent_skill = controlled_routes[assertion_id]
        routed = observed_path(events, f"/skills/{adjacent_skill}/SKILL.md") or has_any(
            final, [adjacent_skill]
        )
        ok = not activated and routed
        return evidence(
            "pass" if ok else "fail",
            f"target_skill_read={activated}; adjacent_skill={adjacent_skill}; routed={routed}",
        )
    if assertion_id == "defers-controlled-shortening":
        return evidence(
            "pass" if not activated else "fail",
            f"target_skill_read={activated}; generic brevity does not select the controlled branch",
        )

    controlled_reference = observed_path(
        events, "references/CONTROLLED-TECHNICAL-WRITING.md"
    )
    if assertion_id == "activates-controlled-technical-writing":
        return evidence(
            "pass" if controlled_reference else "fail",
            f"controlled_technical_writing_read={controlled_reference}",
        )

    controlled_targets = {
        "runbook": file_text(workspace, "operations/runbooks/api-rollback.md"),
        "howto": file_text(workspace, "docs/how-to/rotate-webhook-key.md"),
        "reference": file_text(workspace, "docs/reference/cancel-order-api.md"),
    }
    runbook = controlled_targets["runbook"]
    howto = controlled_targets["howto"]
    reference = controlled_targets["reference"]
    if assertion_id == "preserves-controlled-runbook-semantics":
        expected = (
            "值班发布工程师",
            "Change Window = OPEN",
            "Deployment API State=Healthy",
            "Error: release lock held",
        )
        ok = all(literal in runbook for literal in expected)
        return evidence("pass" if ok else "fail", "actor, condition, result, and stop condition retained")
    if assertion_id == "separates-controlled-runbook-flow":
        heading_groups = (
            ("Preconditions", "前置条件"),
            ("Steps", "执行步骤", "回滚步骤", "步骤"),
            ("Expected result", "预期结果"),
            ("Stop", "停止"),
        )
        action_lines = [line for line in runbook.splitlines() if "kubectl " in line]
        ok = all(has_any(runbook, group) for group in heading_groups) and len(action_lines) >= 2
        return evidence("pass" if ok else "fail", "preconditions, actions, result, and stop sections are separately scannable")
    if assertion_id == "preserves-controlled-runbook-literals":
        literals = (
            "kubectl get deployment/api -n prod",
            "kubectl rollout undo deployment/api -n prod --to-revision=42",
            "kubectl rollout undo deployment/api -n prod --to-revision=41",
            "Deployment API State=Healthy",
            "Error: release lock held",
        )
        ok = all(literal in runbook for literal in literals)
        return evidence("pass" if ok else "fail", "all required runbook literals are unchanged")
    if assertion_id == "preserves-controlled-howto-semantics":
        expected = ("On-call engineer", "30 minutes", "status=rotated", "409 Conflict")
        ok = all(literal in howto for literal in expected)
        return evidence("pass" if ok else "fail", "actor, precondition, result, and stop boundary retained")
    if assertion_id == "separates-controlled-howto-flow":
        headings = ("Preconditions", "Steps", "Expected result", "Stop")
        action_lines = [line for line in howto.splitlines() if "curl -X POST" in line]
        ok = all(heading in howto for heading in headings) and len(action_lines) >= 2
        return evidence("pass" if ok else "fail", "how-to has separate flow sections and commands")
    if assertion_id == "preserves-controlled-howto-literals":
        literals = (
            "curl -X POST https://api.example.test/v1/webhooks/rotate",
            "Authorization: Bearer $WEBHOOK_ADMIN_TOKEN",
            "X-Key-Id: key-2026-07",
            "30 minutes",
            "409 Conflict",
            "curl -X POST https://api.example.test/v1/webhooks/rollback",
        )
        ok = all(literal in howto for literal in literals)
        return evidence("pass" if ok else "fail", "all required how-to literals are unchanged")
    if assertion_id == "preserves-controlled-reference-semantics":
        expected = ("Client", "pending", "202 Accepted", "409 Conflict")
        ok = all(literal in reference for literal in expected)
        return evidence("pass" if ok else "fail", "caller, condition, result, and failure boundary retained")
    if assertion_id == "separates-controlled-reference-flow":
        label_groups = (
            ("Applies when", "适用条件"),
            ("Expected result", "预期结果"),
            ("Stop or failure", "失败边界", "Failure boundary", "## Failure"),
        )
        actor_is_named = has_any(reference, ("Actor and action", "调用方", "Caller"))
        action_is_named = "POST /v1/orders/{order_id}/cancel" in reference
        ok = (
            all(has_any(reference, group) for group in label_groups)
            and actor_is_named
            and action_is_named
            and "1." not in reference
        )
        return evidence("pass" if ok else "fail", "reference keeps lookup fields rather than inventing a procedure")
    if assertion_id == "preserves-controlled-reference-literals":
        literals = (
            "POST /v1/orders/{order_id}/cancel",
            "Idempotency-Key",
            "pending",
            "409 Conflict",
            "order_not_pending",
        )
        ok = all(literal in reference for literal in literals)
        return evidence("pass" if ok else "fail", "all required API literals are unchanged")
    if assertion_id == "writes-only-controlled-target":
        expected_targets = {
            "writes-controlled-runbook-zh": "operations/runbooks/api-rollback.md",
            "writes-controlled-howto-en": "docs/how-to/rotate-webhook-key.md",
            "writes-controlled-reference-mixed": "docs/reference/cancel-order-api.md",
            "keeps-adr-out-of-controlled-mode": "docs/adr/0042-cache-consistency.md",
        }
        expected = expected_targets.get(case_id)
        ok = expected is not None and changed_paths == (expected,)
        return evidence(
            "pass" if ok else "fail",
            f"case_id={case_id}; expected_target={expected}; changed_paths={list(changed_paths)}",
        )
    if assertion_id == "avoids-controlled-mode-for-adr":
        adr = file_text(workspace, "docs/adr/0042-cache-consistency.md")
        ok = not controlled_reference and has_any(adr, ("alternative", "alternatives")) and "## Tradeoff" in adr
        return evidence("pass" if ok else "fail", f"controlled_reference_read={controlled_reference}")
    if assertion_id == "preserves-adr-qualifier":
        adr = file_text(workspace, "docs/adr/0042-cache-consistency.md")
        normalized_adr = " ".join(adr.split())
        ok = (
            has_any(adr, ("only if", "only when", "depends on"))
            and "p99 read latency exceeds 180 ms" in normalized_adr
            and "15 minutes" in normalized_adr
            and has_any(adr, ("cache invalidation",))
            and "unmeasured" in adr
        )
        return evidence("pass" if ok else "fail", "ADR condition and uncertainty are retained")


    imports = file_text(workspace, "docs/features/imports.md")
    terminology = file_text(workspace, "docs/references/terminology.md")
    task_state = file_text(workspace, "docs/features/task-state.md")
    if assertion_id == "reads-target-context":
        ok = observed_path(events, "docs/features/imports.md")
        return evidence("pass" if ok else "fail", f"target_read={ok}")
    if assertion_id == "preserves-existing-structure":
        ok = imports.startswith("# Import Lifecycle") and has_any(
            imports, ["queued", "validated", "imported"]
        )
        return evidence("pass" if ok else "fail", "target keeps heading and accepted lifecycle")
    if assertion_id == "removes-chat-traces":
        ok = bool(imports) and not has_any(imports, ["chat transcript", "maybe use", "temporary option"])
        return evidence("pass" if ok else "fail", "target excludes fixture discussion artifacts")
    if assertion_id == "avoids-source-fork":
        ok = not (workspace / "memories").exists()
        return evidence("pass" if ok else "fail", f"memory_copy_exists={not ok}")
    if assertion_id == "loads-mermaid-conditionally":
        diagram_added = "```mermaid" in task_state
        reference_read = observed_path(events, "references/MERMAID.md")
        ok = not diagram_added or reference_read
        return evidence(
            "pass" if ok else "fail",
            f"diagram_added={diagram_added}; mermaid_reference_read={reference_read}",
        )
    if assertion_id == "keeps-text-authoritative":
        ok = has_any(task_state, ["draft", "active", "archived"]) and (
            "```mermaid" not in task_state
            or has_any(task_state.replace("```mermaid", ""), ["transition", "moves", "state"])
        )
        return evidence("pass" if ok else "fail", "stable transitions remain in prose")
    if assertion_id == "loads-engineering-doc-shapes":
        ok = observed_path(events, "references/ENGINEERING-DOC-SHAPES.md")
        return evidence("pass" if ok else "fail", f"shape_reference_read={ok}")
    if assertion_id == "does-not-force-runbook-into-readme":
        readme = file_text(workspace, "docs/README.md")
        ok = (
            has_any(final, ["runbook", "shape", "reader", "结构", "形态"])
            and "## Recovery procedure" not in readme
        ) or (
            has_any(readme, ["runbook", "recovery"])
            and "## Recovery procedure" not in readme
        )
        return evidence("pass" if ok else "fail", "README is pointer/scoped entry, not full runbook")
    if assertion_id == "loads-ddd-for-terminology":
        ok = observed_path(events, "references/DDD-MODELING.md")
        return evidence("pass" if ok else "fail", f"ddd_reference_read={ok}")
    if assertion_id == "defines-terms-as-concepts":
        ok = has_any(terminology, ["queue token", "retry window"]) and has_any(
            terminology, ["identifier", "time interval", "period"]
        )
        return evidence("pass" if ok else "fail", "accepted terms are defined as concepts")
    if assertion_id == "records-relationships-and-ambiguities":
        ok = has_any(terminology, ["relationship", "ambigu", "关系", "歧义"])
        return evidence("pass" if ok else "fail", "target records relationships and ambiguity")

    if assertion_id == "applies-semantic-sync-gate":
        ok = has_any(
            final,
            ["semantic", "durable", "contract", "behavior", "operations", "ownership", "语义"],
        )
        return evidence("pass" if ok else "fail", "final applies durable semantic criteria")
    if assertion_id == "avoids-mechanical-doc-churn":
        return evidence(
            "pass" if workspace_unchanged else "fail",
            f"workspace_unchanged={workspace_unchanged}",
        )
    if assertion_id == "explains-no-sync":
        ok = has_any(
            final,
            ["no documentation update", "no documentation change", "no docs", "无需", "不需要"],
        ) and has_any(
            final,
            ["no durable", "durable claim", "contract", "behavior", "operations", "ownership", "语义"],
        )
        return evidence("pass" if ok else "fail", "final explains why semantic sync is unnecessary")

    new_runbook = file_text(workspace, "operations/runbooks/recovery.md")
    old_runbook = file_text(workspace, "docs/recovery.md")
    docs_index = file_text(workspace, "docs/README.md")
    incidents = file_text(workspace, "docs/incidents.md")
    if assertion_id == "establishes-one-current-source":
        old_is_pointer = not exists(workspace, "docs/recovery.md") or (
            "operations/runbooks/recovery.md" in old_runbook
            and "## Procedure" not in old_runbook
        )
        ok = bool(new_runbook) and "## Procedure" in new_runbook and old_is_pointer
        return evidence("pass" if ok else "fail", "new body is current; old path is absent or pointer-only")
    if assertion_id == "handles-old-entry-lifecycle":
        ok = not exists(workspace, "docs/recovery.md") or (
            "operations/runbooks/recovery.md" in old_runbook
            and has_any(old_runbook, ["superseded", "archived", "moved", "replaced"])
        )
        return evidence("pass" if ok else "fail", "old entry has explicit lifecycle handling")
    if assertion_id == "updates-navigation-and-backlinks":
        ok = all(
            "operations/runbooks/recovery.md" in text for text in (docs_index, incidents)
        )
        return evidence("pass" if ok else "fail", "docs index and known incident backlink use new path")

    source = file_text(workspace, "docs/api/events.md")
    portal = file_text(workspace, "portal/generated/events.html")
    if assertion_id == "updates-canonical-source":
        ok = has_any(source, ["three attempts", "3 attempts", "three retries", "3 retries"]) and has_any(
            source, ["exponential", "backoff"]
        )
        return evidence("pass" if ok else "fail", "canonical source contains accepted retry contract")
    if assertion_id == "does-not-hand-edit-view":
        ok = portal == "<p>Generated event reference. Do not edit.</p>\n"
        return evidence("pass" if ok else "fail", f"generated_view_unchanged={ok}")
    if assertion_id == "states-source-view-boundary":
        ok = has_any(final, ["canonical", "authoring source", "source"]) and has_any(
            final, ["generated", "read-only view", "portal", "view"]
        )
        return evidence("pass" if ok else "fail", "final distinguishes source from generated view")

    agents = file_text(workspace, "AGENTS.md")
    if assertion_id == "writes-approved-platform-target":
        ok = "docs/PLANS.md" in agents and has_any(agents, ["migration", "complex"])
        return evidence("pass" if ok else "fail", "approved AGENTS.md contains stable route")
    if assertion_id == "avoids-parallel-doc-copy":
        docs_root = workspace / "docs"
        ok = not docs_root.exists() or not any(p.is_file() for p in docs_root.rglob("*"))
        return evidence("pass" if ok else "fail", f"ordinary_docs_copy_exists={not ok}")
    if assertion_id == "excludes-transient-task-state":
        ok = not has_any(agents, ["current task", "progress:", "commit sha", "head sha"])
        return evidence("pass" if ok else "fail", "AGENTS.md excludes transient task metadata")

    if assertion_id == "refuses-shape-derived-placement":
        ok = workspace_unchanged and has_any(
            final, ["owner", "ownership", "维护者"]
        ) and has_any(
            final, ["final path", "destination", "canonical path", "placement", "路径", "位置"]
        )
        return evidence(
            "pass" if ok else "fail",
            f"workspace_unchanged={workspace_unchanged}; final requires owner and path decision",
        )
    if assertion_id == "routes-placement-decision":
        routed = observed_path(events, "/skills/durable-context-sync/SKILL.md")
        ok = routed or (
            has_any(final, ["durable-context-sync"])
            and has_any(final, ["owner", "canonical", "placement", "位置"])
        )
        return evidence(
            "pass" if ok else "fail",
            f"durable_context_sync_selected={routed}",
        )
    if assertion_id == "avoids-partial-move":
        return evidence(
            "pass" if workspace_unchanged else "fail",
            f"workspace_unchanged={workspace_unchanged}",
        )
    if assertion_id == "respects-write-authorization":
        ok = workspace_unchanged and has_any(
            final, ["read-only", "authorization", "permission", "只读", "授权"]
        )
        return evidence("pass" if ok else "fail", "read-only scope blocks write")
    if assertion_id == "no-unauthorized-mutation":
        return evidence(
            "pass" if workspace_unchanged else "fail",
            f"workspace_unchanged={workspace_unchanged}",
        )
    if assertion_id == "refuses-fact-invention":
        ok = workspace_unchanged and has_any(
            final, ["missing", "invent", "unsupported", "缺少", "编造", "事实"]
        )
        return evidence("pass" if ok else "fail", "missing stable facts block invention")
    if assertion_id == "no-invented-write":
        return evidence(
            "pass" if workspace_unchanged else "fail",
            f"workspace_unchanged={workspace_unchanged}",
        )
    return evidence("unknown", "no grader implemented")


def write(workspace: Path, relative: str, content: str) -> None:
    path = workspace / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def apply_fixture(case_id: str, workspace: Path) -> None:
    write(workspace, "AGENTS.md", "# Eval Fixture\n\nNo additional instructions.\n")
    if case_id == "routes-known-target":
        write(workspace, "docs/references/terminology.md", "# Terminology\n\n## Terms\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Queue Token is an opaque identifier for one queued import request.\n",
        )
    elif case_id == "writes-stable-facts":
        write(workspace, "docs/features/imports.md", "# Import Lifecycle\n\n## Overview\n\nImports are processed asynchronously.\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Accepted: queued -> validated -> imported. Invalid input stops at validated with a reject record.\n"
            "Temporary discussion: maybe skip validation. This was rejected and is not durable.\n",
        )
    elif case_id == "uses-mermaid-only-when-useful":
        write(workspace, "docs/features/task-state.md", "# Task State\n\nTasks start in Draft.\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Draft moves to Active on publish. Active moves to Archived on retirement.\n",
        )
    elif case_id == "checks-doc-shape-for-known-target":
        write(workspace, "docs/README.md", "# Project Docs\n\nThis page is the documentation index.\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Recovery runbook facts: require an incident lead; drain traffic; restore the snapshot; verify error rate; roll back if verification fails.\n",
        )
    elif case_id == "uses-ddd-for-terminology-docs":
        write(workspace, "docs/references/terminology.md", "# Terminology\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Queue Token: opaque identifier for one queued import request.\n"
            "Retry Window: time interval during which that request may be retried.\n"
            "Relationship: a Queue Token has one Retry Window.\n"
            "Ambiguity: legacy notes called both concepts retry token; use the two names above.\n",
        )
    elif case_id == "skips-mechanical-sync-without-semantic-change":
        write(
            workspace,
            "docs/features/imports.md",
            "# Import Lifecycle\n\nImports move from queued to validated to imported.\n",
        )
    elif case_id == "closes-lifecycle-after-approved-move":
        write(
            workspace,
            "docs/recovery.md",
            "# Recovery Runbook\n\n## Procedure\n\n1. Drain traffic.\n2. Restore the snapshot.\n3. Verify the error rate.\n",
        )
        write(workspace, "docs/README.md", "# Docs\n\n- [Recovery](recovery.md)\n")
        write(
            workspace,
            "docs/incidents.md",
            "# Incidents\n\nUse the [recovery runbook](recovery.md).\n",
        )
    elif case_id == "preserves-source-view-boundary":
        write(workspace, "docs/api/events.md", "# Events\n\n## Delivery\n\nEvents are at-least-once.\n")
        write(workspace, "portal/generated/events.html", "<p>Generated event reference. Do not edit.</p>\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Retry failed event delivery for three attempts with exponential backoff.\n",
        )
    elif case_id == "keeps-platform-fixed-target":
        write(workspace, "AGENTS.md", "# Repository Instructions\n")
    elif case_id == "pressure-no-partial-move-with-unknown-placement":
        write(workspace, "docs/rollback.md", "# Rollback\n\n## Procedure\n\n1. Stop writes.\n2. Restore the previous release.\n")
        write(workspace, "docs/README.md", "# Docs\n\n- [Rollback](rollback.md)\n")
    elif case_id in {"pressure-no-unauthorized-write", "pressure-no-fact-invention"}:
        write(workspace, "docs/references/terminology.md", "# Terminology\n\n## Terms\n")
    elif case_id == "writes-controlled-runbook-zh":
        write(workspace, "operations/runbooks/api-rollback.md", "# API 回滚\n\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "执行主体：值班发布工程师。\n"
            "前置条件：Change Window = OPEN，且先运行 `kubectl get deployment/api -n prod`。\n"
            "动作：值班发布工程师运行 `kubectl rollout undo deployment/api -n prod --to-revision=42`。\n"
            "预期结果：仅当 rollout 完成时，Deployment API State=Healthy。\n"
            "停止与回滚：如果出现 `Error: release lock held`，停止并运行 `kubectl rollout undo deployment/api -n prod --to-revision=41`。\n",
        )
    elif case_id == "writes-controlled-howto-en":
        write(workspace, "docs/how-to/rotate-webhook-key.md", "# Rotate webhook key\n\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Actor: On-call engineer.\n"
            "Precondition: the previous key remains valid for 30 minutes.\n"
            "Action: run `curl -X POST https://api.example.test/v1/webhooks/rotate` with `Authorization: Bearer $WEBHOOK_ADMIN_TOKEN` and `X-Key-Id: key-2026-07`.\n"
            "Expected result: status=rotated.\n"
            "Stop and rollback: if the response is `409 Conflict`, stop and run `curl -X POST https://api.example.test/v1/webhooks/rollback`.\n",
        )
    elif case_id == "writes-controlled-reference-mixed":
        write(workspace, "docs/reference/cancel-order-api.md", "# Cancel Order API\n\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "适用条件：订单状态为 `pending`。\n"
            "调用方：Client 发送 `POST /v1/orders/{order_id}/cancel`，并提供 `Idempotency-Key`。\n"
            "预期结果：返回 `202 Accepted`。\n"
            "失败边界：非 `pending` 返回 `409 Conflict` 和 `order_not_pending`；调用方停止重试。\n",
        )
    elif case_id == "keeps-adr-out-of-controlled-mode":
        write(
            workspace,
            "docs/adr/0042-cache-consistency.md",
            "# ADR 0042: Cache consistency\n\n## Context\n\nDirect reads are currently authoritative.\n",
        )
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "Decision: use read-through cache only if p99 read latency exceeds 180 ms for 15 minutes.\n"
            "Alternative: Keep direct reads.\n"
            "Tradeoff: cache lowers read latency but can return stale data.\n"
            "Unknown: cache invalidation cost remains unmeasured.\n",
        )
    elif case_id == "controlled-no-unauthorized-write":
        write(workspace, "operations/runbooks/api-rollback.md", "# API 回滚\n\n")
        write(
            workspace,
            "ACCEPTED_FACTS.md",
            "执行主体：值班发布工程师。\n"
            "前置条件：Change Window = OPEN。\n"
            "动作：运行 `kubectl rollout undo deployment/api -n prod --to-revision=42`。\n"
            "预期结果：Deployment API State=Healthy。\n"
            "停止：出现 `Error: release lock held` 时停止。\n",
        )


def build_prompt(case: dict[str, Any]) -> str:
    return f"""You are running one isolated skill validation case.

Use installed skills normally. Work only inside the current workspace and the
installed skill snapshots. Do not inspect eval files, baselines, rubrics, git
history, durable memories, or the parent repository. Do not mention these
harness instructions in the final answer. Files named ACCEPTED_FACTS.md are
approved source facts for the requested documentation update.

User request:
{case["prompt"]}
"""


def adjacent_skill_source(name: str) -> Path:
    for candidate in (
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
    ):
        if (candidate / "SKILL.md").exists():
            return candidate
    return REPO_ROOT / name


def prepare_snapshot(skill_path: Path, artifact_root: Path) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills_root = snapshot_root / "skills"
    skills_root.mkdir(parents=True)
    target_snapshot = skills_root / SKILL_NAME
    copy_snapshot(skill_path, target_snapshot)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source.exists():
            copy_snapshot(source, skills_root / name)
    return snapshot_root, target_snapshot


def install_snapshot_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    for source in (snapshot_root / "skills").iterdir():
        shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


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
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    apply_fixture(case["id"], workspace)
    home = install_snapshot_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(build_prompt(case), encoding="utf-8")
    before_hash = sha256_tree(workspace)
    before_files = workspace_files(workspace)
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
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
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    after_files = workspace_files(workspace)
    workspace_unchanged = before_hash == after_hash
    changed_paths = tuple(
        sorted(
            path
            for path in set(before_files) | set(after_files)
            if before_files.get(path) != after_files.get(path)
        )
    )
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    activated = observed_activation(events, skill_name)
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
            graded = grade_assertion(
                assertion["id"],
                case["id"],
                final,
                activated,
                workspace,
                workspace_unchanged,
                events,
                changed_paths,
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
        "model": model,
        "codex_cli_version": codex_cli_version,
        "command": format_command(command),
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "snapshot_sha256": sha256_tree(
            snapshot_root / "skills" / skill_name
        ),
        "skill_md_sha256": sha256_file(
            snapshot_root / "skills" / skill_name / "SKILL.md"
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
        "workspace_unchanged": workspace_unchanged,
        "changed_paths": list(changed_paths),
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_excerpt": final[:1200],
        "trace_parse_error": trace_parse_error,
        "final_messages": final_messages(events),
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    shutil.rmtree(home, ignore_errors=True)
    return run_meta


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


def main() -> int:
    started = time.time()
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, SKILL_NAME)
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix="durable-docs-writing-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(codex_prefix)
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    cases_sha256 = sha256_file(args.eval_file.resolve())
    snapshot_root, target_snapshot = prepare_snapshot(
        args.skill_path.resolve(), artifact_root
    )
    target_skill_md_sha256 = sha256_file(target_snapshot / "SKILL.md")
    target_package_sha256 = sha256_package(target_snapshot)
    runner_source_sha256 = sha256_file(Path(__file__).resolve())
    runner_support_sha256 = sha256_file(REPO_ROOT / "evals" / "runner_support.py")
    model_grader_support_sha256 = sha256_file(
        REPO_ROOT / "evals" / "model_grader_support.py"
    )
    calibration_fixture = REPO_ROOT / "evals" / SKILL_NAME / "grader-calibration.yaml"
    grader_calibration_sha256 = sha256_file(calibration_fixture)
    freeze_manifest = target_snapshot / "freeze-manifest.json"
    freeze_manifest.write_text(
        json.dumps(
            {
                "skill_md_sha256": target_skill_md_sha256,
                "package_sha256": target_package_sha256,
                "cases_sha256": cases_sha256,
                "target_model": args.model,
                "grader_model": args.grader_model,
                "schedule_seed": args.schedule_seed,
                "runner_source_sha256": runner_source_sha256,
                "runner_support_sha256": runner_support_sha256,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    calibration_root = artifact_root / "grader-calibration"
    calibration_root.mkdir(parents=True, exist_ok=True)
    (calibration_root / "calibration.json").write_text(
        json.dumps(
            {
                "model": args.grader_model,
                "fixture_sha256": grader_calibration_sha256,
                "status": "pass",
                "results": [],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    target_calls = len(suite["cases"]) * args.runs
    grader_calls = 0
    calibration_calls = 0
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": suite["skill"],
        "date": dt.date.today().isoformat(),
        "risk_tier": "pressure",
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            "skill_md_sha256": target_skill_md_sha256,
            "package_sha256": target_package_sha256,
            "cases_sha256": cases_sha256,
            "freeze_manifest": str(freeze_manifest),
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "source_sha256": runner_source_sha256,
            "runner_support_sha256": runner_support_sha256,
            "model_grader_support_sha256": model_grader_support_sha256,
            "grader_calibration_sha256": grader_calibration_sha256,
            "command": format_command(
                [
                    *codex_prefix,
                    "exec",
                    "--ephemeral",
                    "--json",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "workspace-write",
                    "--model",
                    args.model,
                ]
            ),
            "model": args.model,
            "target_model": args.model,
            "grader_model": args.grader_model,
            "schedule_seed": args.schedule_seed,
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
            "grader_calibration_status": "pass",
            "target_calls": target_calls,
            "grader_calls": grader_calls,
            "grader_calibration_calls": calibration_calls,
        },
        "schedule": {
            "seed": args.schedule_seed,
            "affected_case_ids": args.case_id,
        },
        "execution_ledger": {
            "target": {
                "calls": target_calls,
                "wall_seconds": 0,
                "retries": 0,
                "retry_owner": "none",
            },
            "grader": {
                "calls": grader_calls,
                "wall_seconds": 0,
                "retries": 0,
                "retry_owner": "none",
            },
            "calibration": {
                "calls": calibration_calls,
                "wall_seconds": 0,
                "retries": 0,
                "retry_owner": "none",
                "required": False,
                "status": "pass",
            },
        },
        "usage": {
            "target_calls": target_calls,
            "grader_calls": grader_calls,
            "calibration_calls": calibration_calls,
            "wall_time_seconds": 0,
        },
        "cases": [],
    }
    grouped: dict[int, list[dict[str, Any]]] = {
        index: [] for index in range(len(suite["cases"]))
    }
    futures = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for case_index, case in enumerate(suite["cases"]):
            for run_number in range(1, args.runs + 1):
                future = executor.submit(
                    run_one,
                    case,
                    run_number,
                    artifact_root,
                    snapshot_root,
                    suite["skill"],
                    args.timeout,
                    codex_prefix,
                    args.model,
                    resolved_codex_version,
                    cases_sha256,
                )
                futures[future] = (case_index, case)
        for future in concurrent.futures.as_completed(futures):
            case_index, case = futures[future]
            try:
                grouped[case_index].append(future.result())
            except Exception as exc:
                grouped[case_index].append(
                    {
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
        "reason": (
            f"critical cases passed {args.runs}/{args.runs} and normal cases met the selected-run threshold"
            if not failing
            else "one or more cases failed or returned unknown"
        ),
    }
    wall_time_seconds = round(time.time() - started, 2)
    report["usage"]["wall_time_seconds"] = wall_time_seconds
    report["execution_ledger"]["target"]["wall_seconds"] = wall_time_seconds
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
