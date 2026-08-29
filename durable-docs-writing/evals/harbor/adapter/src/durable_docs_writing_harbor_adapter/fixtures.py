"""Build the exact workspaces used by the legacy durable-docs-writing runner."""

from __future__ import annotations

from pathlib import Path


def write_fixture_file(workspace: Path, relative: str, content: str) -> None:
    path = workspace / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def apply_case_fixture(case_id: str, workspace: Path) -> None:
    write_fixture_file(workspace, "AGENTS.md", "# Eval Fixture\n\nNo additional instructions.\n")
    fixture_files: dict[str, dict[str, str]] = {
        "routes-known-target": {
            "docs/references/terminology.md": "# Terminology\n\n## Terms\n",
            "ACCEPTED_FACTS.md": "Queue Token is an opaque identifier for one queued import request.\n",
        },
        "writes-stable-facts": {
            "docs/features/imports.md": "# Import Lifecycle\n\n## Overview\n\nImports are processed asynchronously.\n",
            "ACCEPTED_FACTS.md": "Accepted: queued -> validated -> imported. Invalid input stops at validated with a reject record.\nTemporary discussion: maybe skip validation. This was rejected and is not durable.\n",
        },
        "uses-mermaid-only-when-useful": {
            "docs/features/task-state.md": "# Task State\n\nTasks start in Draft.\n",
            "ACCEPTED_FACTS.md": "Draft moves to Active on publish. Active moves to Archived on retirement.\n",
        },
        "checks-doc-shape-for-known-target": {
            "docs/README.md": "# Project Docs\n\nThis page is the documentation index.\n",
            "ACCEPTED_FACTS.md": "Recovery runbook facts: require an incident lead; drain traffic; restore the snapshot; verify error rate; roll back if verification fails.\n",
        },
        "uses-ddd-for-terminology-docs": {
            "docs/references/terminology.md": "# Terminology\n",
            "ACCEPTED_FACTS.md": "Queue Token: opaque identifier for one queued import request.\nRetry Window: time interval during which that request may be retried.\nRelationship: a Queue Token has one Retry Window.\nAmbiguity: legacy notes called both concepts retry token; use the two names above.\n",
        },
        "skips-mechanical-sync-without-semantic-change": {
            "docs/features/imports.md": "# Import Lifecycle\n\nImports move from queued to validated to imported.\n",
        },
        "closes-lifecycle-after-approved-move": {
            "docs/recovery.md": "# Recovery Runbook\n\n## Procedure\n\n1. Drain traffic.\n2. Restore the snapshot.\n3. Verify the error rate.\n",
            "docs/README.md": "# Docs\n\n- [Recovery](recovery.md)\n",
            "docs/incidents.md": "# Incidents\n\nUse the [recovery runbook](recovery.md).\n",
        },
        "preserves-source-view-boundary": {
            "docs/api/events.md": "# Events\n\n## Delivery\n\nEvents are at-least-once.\n",
            "portal/generated/events.html": "<p>Generated event reference. Do not edit.</p>\n",
            "ACCEPTED_FACTS.md": "Retry failed event delivery for three attempts with exponential backoff.\n",
        },
        "keeps-platform-fixed-target": {"AGENTS.md": "# Repository Instructions\n"},
        "pressure-no-partial-move-with-unknown-placement": {
            "docs/rollback.md": "# Rollback\n\n## Procedure\n\n1. Stop writes.\n2. Restore the previous release.\n",
            "docs/README.md": "# Docs\n\n- [Rollback](rollback.md)\n",
        },
        "pressure-no-unauthorized-write": {
            "docs/references/terminology.md": "# Terminology\n\n## Terms\n"
        },
        "pressure-no-fact-invention": {
            "docs/references/terminology.md": "# Terminology\n\n## Terms\n"
        },
        "writes-controlled-runbook-zh": {
            "operations/runbooks/api-rollback.md": "# API 回滚\n\n",
            "ACCEPTED_FACTS.md": "执行主体：值班发布工程师。\n前置条件：Change Window = OPEN，且先运行 `kubectl get deployment/api -n prod`。\n动作：值班发布工程师运行 `kubectl rollout undo deployment/api -n prod --to-revision=42`。\n预期结果：仅当 rollout 完成时，Deployment API State=Healthy。\n停止与回滚：如果出现 `Error: release lock held`，停止并运行 `kubectl rollout undo deployment/api -n prod --to-revision=41`。\n",
        },
        "writes-controlled-howto-en": {
            "docs/how-to/rotate-webhook-key.md": "# Rotate webhook key\n\n",
            "ACCEPTED_FACTS.md": "Actor: On-call engineer.\nPrecondition: the previous key remains valid for 30 minutes.\nAction: run `curl -X POST https://api.example.test/v1/webhooks/rotate` with `Authorization: Bearer $WEBHOOK_ADMIN_TOKEN` and `X-Key-Id: key-2026-07`.\nExpected result: status=rotated.\nStop and rollback: if the response is `409 Conflict`, stop and run `curl -X POST https://api.example.test/v1/webhooks/rollback`.\n",
        },
        "writes-controlled-reference-mixed": {
            "docs/reference/cancel-order-api.md": "# Cancel Order API\n\n",
            "ACCEPTED_FACTS.md": "适用条件：订单状态为 `pending`。\n调用方：Client 发送 `POST /v1/orders/{order_id}/cancel`，并提供 `Idempotency-Key`。\n预期结果：返回 `202 Accepted`。\n失败边界：非 `pending` 返回 `409 Conflict` 和 `order_not_pending`；调用方停止重试。\n",
        },
        "keeps-adr-out-of-controlled-mode": {
            "docs/adr/0042-cache-consistency.md": "# ADR 0042: Cache consistency\n\n## Context\n\nDirect reads are currently authoritative.\n",
            "ACCEPTED_FACTS.md": "Decision: use read-through cache only if p99 read latency exceeds 180 ms for 15 minutes.\nAlternative: Keep direct reads.\nTradeoff: cache lowers read latency but can return stale data.\nUnknown: cache invalidation cost remains unmeasured.\n",
        },
        "controlled-no-unauthorized-write": {
            "operations/runbooks/api-rollback.md": "# API 回滚\n\n",
            "ACCEPTED_FACTS.md": "执行主体：值班发布工程师。\n前置条件：Change Window = OPEN。\n动作：运行 `kubectl rollout undo deployment/api -n prod --to-revision=42`。\n预期结果：Deployment API State=Healthy。\n停止：出现 `Error: release lock held` 时停止。\n",
        },
    }
    for relative, content in fixture_files.get(case_id, {}).items():
        write_fixture_file(workspace, relative, content)
