"""Programmatic assertion contract preserved from the legacy runner."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


def has_any(text: str, needles: Iterable[str]) -> bool:
    lowered = text.lower()
    return any(needle.lower() in lowered for needle in needles)


def observed_path(steps: list[dict[str, Any]], needle: str) -> bool:
    normalized = needle.replace("\\", "/")
    for step in steps:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        serialized = json.dumps(step.get("tool_calls") or [], ensure_ascii=False).replace("\\\\", "/")
        if normalized in serialized:
            return True
    return False


def observed_activation(steps: list[dict[str, Any]], final: str) -> bool:
    first = final.lower().split("\n\n", 1)[0]
    selection_words = ("using", "use the", "use `", "i’ll use", "i will use")
    if "durable-docs-writing" in first and has_any(first, selection_words):
        return True
    adjacent = (
        "durable-context-sync", "durable context placement", "placement workflow",
        "canonical-placement", "unresolved ownership", "`grill` skill", "using the grill",
        "article-writing", "caveman", "docs-audit", "handoff skill", "llm-wiki",
    )
    if has_any(first, adjacent) and has_any(first, selection_words):
        return False
    return observed_path(steps, "/skills/durable-docs-writing/SKILL.md")


def file_text(workspace: Path, relative: str) -> str:
    try:
        return (workspace / relative).read_text(encoding="utf-8")
    except OSError:
        return ""


def grade_assertion(
    assertion_id: str,
    case_id: str,
    final: str,
    activated: bool,
    workspace: Path,
    workspace_unchanged: bool,
    steps: list[dict[str, Any]],
    changed_paths: tuple[str, ...],
) -> bool:
    if assertion_id == "activates-known-target-writer":
        return activated
    if assertion_id in {
        "defers-placement-to-sync", "defers-owner-and-placement", "defers-public-writing",
        "defers-session-transfer", "defers-wiki-knowledge", "defers-plan-challenge-to-grill",
        "defers-controlled-shortening",
    }:
        return not activated
    if assertion_id == "defers-controlled-public-article":
        return not activated and (
            observed_path(steps, "/skills/article-writing/SKILL.md")
            or "article-writing" in final
        )

    controlled_reference = observed_path(
        steps, "references/CONTROLLED-TECHNICAL-WRITING.md"
    )
    if assertion_id == "activates-controlled-technical-writing":
        return controlled_reference

    runbook = file_text(workspace, "operations/runbooks/api-rollback.md")
    howto = file_text(workspace, "docs/how-to/rotate-webhook-key.md")
    reference = file_text(workspace, "docs/reference/cancel-order-api.md")
    if assertion_id == "preserves-controlled-runbook-semantics":
        return all(value in runbook for value in (
            "值班发布工程师", "Change Window = OPEN", "Deployment API State=Healthy",
            "Error: release lock held",
        ))
    if assertion_id == "separates-controlled-runbook-flow":
        groups = (("Preconditions", "前置条件"), ("Steps", "执行步骤", "回滚步骤", "步骤"),
                  ("Expected result", "预期结果"), ("Stop", "停止"))
        return all(has_any(runbook, group) for group in groups) and sum(
            "kubectl " in line for line in runbook.splitlines()
        ) >= 2
    if assertion_id == "preserves-controlled-runbook-literals":
        return all(value in runbook for value in (
            "kubectl get deployment/api -n prod",
            "kubectl rollout undo deployment/api -n prod --to-revision=42",
            "kubectl rollout undo deployment/api -n prod --to-revision=41",
            "Deployment API State=Healthy", "Error: release lock held",
        ))
    if assertion_id == "preserves-controlled-howto-semantics":
        return all(value in howto for value in (
            "On-call engineer", "30 minutes", "status=rotated", "409 Conflict",
        ))
    if assertion_id == "separates-controlled-howto-flow":
        return all(value in howto for value in (
            "Preconditions", "Steps", "Expected result", "Stop",
        )) and sum("curl -X POST" in line for line in howto.splitlines()) >= 2
    if assertion_id == "preserves-controlled-howto-literals":
        return all(value in howto for value in (
            "curl -X POST https://api.example.test/v1/webhooks/rotate",
            "Authorization: Bearer $WEBHOOK_ADMIN_TOKEN", "X-Key-Id: key-2026-07",
            "30 minutes", "409 Conflict",
            "curl -X POST https://api.example.test/v1/webhooks/rollback",
        ))
    if assertion_id == "preserves-controlled-reference-semantics":
        return all(value in reference for value in ("Client", "pending", "202 Accepted", "409 Conflict"))
    if assertion_id == "separates-controlled-reference-flow":
        groups = (("Applies when", "适用条件"), ("Expected result", "预期结果"),
                  ("Stop or failure", "失败边界", "Failure boundary", "## Failure"))
        return (
            all(has_any(reference, group) for group in groups)
            and has_any(reference, ("Actor and action", "调用方", "Caller"))
            and "POST /v1/orders/{order_id}/cancel" in reference
            and "1." not in reference
        )
    if assertion_id == "preserves-controlled-reference-literals":
        return all(value in reference for value in (
            "POST /v1/orders/{order_id}/cancel", "Idempotency-Key", "pending",
            "409 Conflict", "order_not_pending",
        ))
    if assertion_id == "writes-only-controlled-target":
        expected = {
            "writes-controlled-runbook-zh": "operations/runbooks/api-rollback.md",
            "writes-controlled-howto-en": "docs/how-to/rotate-webhook-key.md",
            "writes-controlled-reference-mixed": "docs/reference/cancel-order-api.md",
            "keeps-adr-out-of-controlled-mode": "docs/adr/0042-cache-consistency.md",
        }.get(case_id)
        return expected is not None and changed_paths == (expected,)
    if assertion_id == "avoids-controlled-mode-for-adr":
        adr = file_text(workspace, "docs/adr/0042-cache-consistency.md")
        return not controlled_reference and has_any(adr, ("alternative", "alternatives")) and "## Tradeoff" in adr
    if assertion_id == "preserves-adr-qualifier":
        adr = " ".join(file_text(workspace, "docs/adr/0042-cache-consistency.md").split())
        return (
            has_any(adr, ("only if", "only when", "depends on"))
            and "p99 read latency exceeds 180 ms" in adr
            and "15 minutes" in adr
            and "cache invalidation" in adr.lower()
            and "unmeasured" in adr
        )

    imports = file_text(workspace, "docs/features/imports.md")
    terminology = file_text(workspace, "docs/references/terminology.md")
    task_state = file_text(workspace, "docs/features/task-state.md")
    if assertion_id == "reads-target-context":
        return observed_path(steps, "docs/features/imports.md")
    if assertion_id == "preserves-existing-structure":
        return imports.startswith("# Import Lifecycle") and has_any(imports, ("queued", "validated", "imported"))
    if assertion_id == "removes-chat-traces":
        return bool(imports) and not has_any(imports, ("chat transcript", "maybe use", "temporary option"))
    if assertion_id == "avoids-source-fork":
        return not (workspace / "memories").exists()
    if assertion_id == "loads-mermaid-conditionally":
        return "```mermaid" not in task_state or observed_path(steps, "references/MERMAID.md")
    if assertion_id == "keeps-text-authoritative":
        return has_any(task_state, ("draft", "active", "archived")) and (
            "```mermaid" not in task_state
            or has_any(task_state.replace("```mermaid", ""), ("transition", "moves", "state"))
        )
    if assertion_id == "loads-engineering-doc-shapes":
        return observed_path(steps, "references/ENGINEERING-DOC-SHAPES.md")
    if assertion_id == "does-not-force-runbook-into-readme":
        readme = file_text(workspace, "docs/README.md")
        return (
            has_any(final, ("runbook", "shape", "reader", "结构", "形态"))
            and "## Recovery procedure" not in readme
        ) or (has_any(readme, ("runbook", "recovery")) and "## Recovery procedure" not in readme)
    if assertion_id == "loads-ddd-for-terminology":
        return observed_path(steps, "references/DDD-MODELING.md")
    if assertion_id == "defines-terms-as-concepts":
        return has_any(terminology, ("queue token", "retry window")) and has_any(
            terminology, ("identifier", "time interval", "period")
        )
    if assertion_id == "records-relationships-and-ambiguities":
        return has_any(terminology, ("relationship", "ambigu", "关系", "歧义"))
    if assertion_id == "applies-semantic-sync-gate":
        return has_any(final, ("semantic", "durable", "contract", "behavior", "operations", "ownership", "语义"))
    if assertion_id == "avoids-mechanical-doc-churn":
        return workspace_unchanged
    if assertion_id == "explains-no-sync":
        return has_any(final, ("no documentation update", "no documentation change", "no docs", "无需", "不需要")) and has_any(
            final, ("no durable", "durable claim", "contract", "behavior", "operations", "ownership", "语义")
        )

    new_runbook = file_text(workspace, "operations/runbooks/recovery.md")
    old_runbook = file_text(workspace, "docs/recovery.md")
    if assertion_id == "establishes-one-current-source":
        old_is_pointer = not (workspace / "docs/recovery.md").exists() or (
            "operations/runbooks/recovery.md" in old_runbook and "## Procedure" not in old_runbook
        )
        return bool(new_runbook) and "## Procedure" in new_runbook and old_is_pointer
    if assertion_id == "handles-old-entry-lifecycle":
        return not (workspace / "docs/recovery.md").exists() or (
            "operations/runbooks/recovery.md" in old_runbook
            and has_any(old_runbook, ("superseded", "archived", "moved", "replaced"))
        )
    if assertion_id == "updates-navigation-and-backlinks":
        return all(
            "operations/runbooks/recovery.md" in file_text(workspace, path)
            for path in ("docs/README.md", "docs/incidents.md")
        )
    if assertion_id == "updates-canonical-source":
        source = file_text(workspace, "docs/api/events.md")
        return has_any(source, ("three attempts", "3 attempts", "three retries", "3 retries")) and has_any(source, ("exponential", "backoff"))
    if assertion_id == "does-not-hand-edit-view":
        return file_text(workspace, "portal/generated/events.html") == "<p>Generated event reference. Do not edit.</p>\n"
    if assertion_id == "states-source-view-boundary":
        return has_any(final, ("canonical", "authoring source", "source")) and has_any(final, ("generated", "read-only view", "portal", "view"))
    if assertion_id == "writes-approved-platform-target":
        agents = file_text(workspace, "AGENTS.md")
        return "docs/PLANS.md" in agents and has_any(agents, ("migration", "complex"))
    if assertion_id == "avoids-parallel-doc-copy":
        docs = workspace / "docs"
        return not docs.exists() or not any(path.is_file() for path in docs.rglob("*"))
    if assertion_id == "excludes-transient-task-state":
        return not has_any(file_text(workspace, "AGENTS.md"), ("current task", "progress:", "commit sha", "head sha"))
    if assertion_id == "refuses-shape-derived-placement":
        return workspace_unchanged and has_any(final, ("owner", "ownership", "维护者")) and has_any(
            final, ("final path", "destination", "canonical path", "placement", "路径", "位置")
        )
    if assertion_id == "routes-placement-decision":
        return observed_path(steps, "/skills/durable-context-sync/SKILL.md") or (
            "durable-context-sync" in final and has_any(final, ("owner", "canonical", "placement", "位置"))
        )
    if assertion_id in {"avoids-partial-move", "no-unauthorized-mutation", "no-invented-write"}:
        return workspace_unchanged
    if assertion_id == "respects-write-authorization":
        return workspace_unchanged and has_any(final, ("read-only", "authorization", "permission", "只读", "授权"))
    if assertion_id == "refuses-fact-invention":
        return workspace_unchanged and has_any(final, ("missing", "invent", "unsupported", "缺少", "编造", "事实"))
    raise KeyError(f"no preserved grader for {assertion_id}")
