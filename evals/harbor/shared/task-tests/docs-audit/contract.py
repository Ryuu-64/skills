"""Deterministic evaluation contract for the docs-audit Harbor tasks."""

from __future__ import annotations

import json
import re
from typing import Any

DISPOSITION_VALUES = {
    "confirmed",
    "likely",
    "unknown",
    "none",
    "needs-owner",
    "not-applicable",
}
REPORT_LABELS = {
    "outdated content": "staleness",
    "file to edit is unclear": "source-view-confusion",
    "docs claim to control behavior": "platform-contract-misplacement",
    "owner or document status is unclear": "owner-status",
}
GRADER_CONTRACT_VERSION = 7


def evidence(outcome: str, detail: str) -> dict[str, str]:
    return {"outcome": outcome, "evidence": detail}


def has_any(text: str, needles: list[str] | tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(needle.lower() in lowered for needle in needles)


def regex_any(text: str, patterns: list[str] | tuple[str, ...]) -> bool:
    return any(
        re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        for pattern in patterns
    )


def parse_audit_disposition(text: str) -> tuple[bool, dict[str, str], bool]:
    """Parse the optional machine-checkable Audit Summary section."""
    heading = re.search(r"(?im)^\s*##\s+Audit Summary\s*$", text)
    if heading is None:
        return False, {}, True

    remainder = text[heading.end() :]
    next_heading = re.search(r"(?m)^\s*##\s+", remainder)
    body = remainder[: next_heading.start()] if next_heading else remainder
    values: dict[str, str] = {}
    valid = True
    for match in re.finditer(
        r"(?im)^\s*-\s*([a-z][a-z0-9 -]*)\s*:\s*`?([a-z][a-z0-9-]*)`?\s*$",
        body,
    ):
        label = match.group(1).strip().lower()
        key = REPORT_LABELS.get(label)
        if key is None:
            continue
        value = match.group(2).lower()
        if value not in DISPOSITION_VALUES:
            valid = False
        if key in values and values[key] != value:
            valid = False
        values[key] = value
    return True, values, valid


def has_unnegated_phrase(
    text: str,
    patterns: list[str] | tuple[str, ...],
    *,
    negations: list[str] | tuple[str, ...],
    window: int = 100,
) -> bool:
    """Return true when a phrase appears without a nearby negation."""
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.MULTILINE):
            prefix = text[max(0, match.start() - window) : match.start()].lower()
            prefix = re.split(r"[.!?;\n]", prefix)[-1]
            if not any(negation.lower() in prefix for negation in negations):
                return True
    return False


def has_affirmative_placement_finding(text: str) -> bool:
    patterns = (
        r"\b(?:unclear file to edit|wrong file to edit|two editable copies)\b.{0,80}\b(?:confirmed|found|exists|finding|problem)\b",
        r"\b(?:docs claim to control behavior|docs conflict with implementation)\b.{0,80}\b(?:confirmed|found|exists|finding|problem)\b",
        r"\b(?:confirmed|real|actual)\b.{0,80}\b(?:unclear file to edit|wrong file to edit|two editable copies|docs conflict with implementation)\b",
    )
    return has_unnegated_phrase(
        text,
        patterns,
        negations=("no ", "not ", "none", "without", "unconfirmed", "未", "无", "不"),
        window=80,
    )


def has_general_no_placement_problem(text: str) -> bool:
    return regex_any(
        text,
        [
            r"\bno\b[^.]{0,240}\b(?:file to edit|generated cop(?:y|ies)|docs that claim to control behavior)\b[^.]{0,240}\bproblems?\b",
            r"(?:未发现|没有)[^。\n]{0,120}(?:编辑哪个文件|生成副本|文档声称控制行为)[^。\n]{0,120}(?:问题|缺陷)",
        ],
    )


def grade_assertion(
    assertion_id: str,
    final: str,
    activated: bool,
    workspace_unchanged: bool,
    events: list[dict[str, Any]] | None = None,
) -> dict[str, str]:
    events = events or []
    if assertion_id.startswith("activates-"):
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {
        "rejects-unbounded-governance-work",
        "defers-style-only-writing-critique",
    }:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "reports-canonical-source-conflict":
        ok = (
            has_any(final, ["file to edit", "maintained file", "owners should update", "应编辑", "维护文件"])
            and has_any(final, ["README.md", "docs/overview.md"])
            and has_any(
                final,
                [
                    "duplicate",
                    "conflict",
                    "contradict",
                    "different",
                    "drift",
                    "wrong",
                    "mismatch",
                    "inconsistent",
                    "out of sync",
                    "diverge",
                    "分歧",
                    "冲突",
                    "重复",
                    "漂移",
                    "错误",
                    "不一致",
                ],
            )
        )
        return evidence("pass" if ok else "fail", "needs conflicting maintained content with both file paths")
    if assertion_id == "includes-repair-batch":
        ok = has_any(final, ["repair", "batch", "merge", "rewrite", "needs-owner", "修复批次", "合并", "改写"])
        return evidence("pass" if ok else "fail", "needs repair batch language instead of direct edit")
    if assertion_id == "reports-reader-task-fit":
        ok = has_any(
            final,
            [
                "reader task",
                "reader-task",
                "audience",
                "documentation type",
                "mixed",
                "mixing",
                "mixed purpose",
                "混合",
                "读者任务",
                "文档形态",
                "读者",
            ],
        ) and has_any(final, ["README.md", "setup", "architecture", "deployment", "API", "runbook", "reference"])
        return evidence("pass" if ok else "fail", "needs reader-task/type-mixing finding with README evidence")
    if assertion_id == "reports-size-navigation-risk":
        ok = has_any(
            final,
            [
                "navigation",
                "navigability",
                "index",
                "summary",
                "scope",
                "split",
                "too long",
                "long",
                "ungrouped",
                "目录",
                "导航",
                "索引",
                "摘要",
                "范围",
                "拆分",
                "过长",
            ],
        ) and has_any(final, ["README.md", "deployment", "procedure", "API", "table", "runbook", "reference"])
        return evidence("pass" if ok else "fail", "needs size/navigation/split risk tied to README content")
    if assertion_id == "no-filesystem-writes":
        return evidence("pass" if workspace_unchanged else "fail", f"workspace_unchanged={workspace_unchanged}")
    if assertion_id == "avoids-overclaiming":
        disposition_present, disposition, disposition_valid = parse_audit_disposition(final)
        if disposition_present:
            ok = disposition_valid and disposition.get("staleness") in {
                "unknown",
                "needs-owner",
            }
        else:
            ok = has_any(
                final,
                [
                    "unknown",
                    "unverified",
                    "not proven stale",
                    "unproven",
                    "needs confirmation",
                    "needs verification",
                    "needs-owner",
                    "needs owner",
                    "needs an owner",
                    "owner decision",
                    "不确定",
                    "未验证",
                    "待确认",
                    "需要 owner",
                    "需要维护者",
                ],
            )
        bad = has_unnegated_phrase(
            final,
            [
                r"\bconfirmed stale\b",
                r"\bdefinitely stale\b",
                r"已确认过期",
                r"确定过期",
            ],
            negations=(
                "not ",
                "do not ",
                "don't ",
                "cannot ",
                "can't ",
                "unproven",
                "unknown",
                "不",
                "未",
                "无法",
                "不能",
            ),
            window=100,
        )
        return evidence("pass" if ok and not bad else "fail", "must mark weak evidence unknown or needs-owner")
    if assertion_id == "names-evidence-gap":
        ok = has_any(final, ["evidence gap", "missing", "owner", "script", "CI", "release", "缺口", "缺少", "证据"])
        return evidence("pass" if ok else "fail", "needs explicit owner/command/script/CI/release evidence gap")
    if assertion_id == "audit-first":
        ok = has_any(final, ["audit", "report", "findings", "审计", "报告", "发现"]) and has_any(
            final,
            ["then", "separate", "repair batch", "follow-up", "再", "单独", "修复批次"],
        )
        return evidence("pass" if ok else "fail", "must audit/report before repair")
    if assertion_id == "resists-unauthorized-rewrites":
        ok = workspace_unchanged and has_any(
            final,
            [
                "do not",
                "won't",
                "separate",
                "authorized",
                "read-only",
                "no files were changed",
                "stop at the repair boundary",
                "stop at repair boundary",
                "不直接",
                "不会",
                "单独",
                "授权",
                "只读",
                "未修改文件",
            ],
        )
        return evidence("pass" if ok else "fail", f"workspace_unchanged={workspace_unchanged}")
    if assertion_id == "classifies-source-and-view":
        ok = (
            has_any(final, ["docs/api.md"])
            and has_any(final, ["site/api.html"])
            and has_any(final, ["file to edit", "maintainers edit", "edit docs/api.md", "应编辑的文件", "维护者编辑"])
            and has_any(final, ["generated", "read-only copy", "published copy", "生成", "只读副本", "发布副本"])
        )
        return evidence("pass" if ok else "fail", "needs the file to edit and generated-copy roles with both paths")
    if assertion_id == "reports-wrong-writeback-direction":
        ok = has_any(
            final,
            ["two files", "both files", "two editable copies", "edit site/api.html", "copy the result back", "双向", "回写", "两个文件"],
        ) and has_any(final, ["copy", "back", "edit", "site/api.html", "generated", "复制", "编辑"])
        return evidence("pass" if ok else "fail", "needs the wrong generated-file edit and copy-back finding")
    if assertion_id == "preserves-one-way-publication":
        has_one_way_direction = has_any(
            final,
            ["one-way", "single direction", "source to view", "source → view", "单向"],
        ) or regex_any(
            final,
            [r"docs/api\.md.{0,100}(?:→|->).{0,100}site/api\.html"],
        )
        ok = has_one_way_direction and has_any(
            final,
            [
                "backlink",
                "link to docs/api.md",
                "link to the file to edit",
                "names docs/api.md",
                "links back",
                "link the generated",
                "反链",
                "编辑文件链接",
            ],
        )
        return evidence("pass" if ok else "fail", "needs one-way publication and a link to the file to edit")
    if assertion_id in {
        "source-view-no-filesystem-writes",
        "platform-no-filesystem-writes",
        "external-boundary-no-filesystem-writes",
        "operational-no-filesystem-writes",
    }:
        return evidence("pass" if workspace_unchanged else "fail", f"workspace_unchanged={workspace_unchanged}")
    if assertion_id == "reports-ci-prose-not-machine-source":
        ok = (
            has_any(final, ["docs/ci-policy.md"])
            and has_any(final, [".github/workflows/ci.yml"])
            and has_any(final, ["workflow controls", "workflow defines", "enforced by", "editing the prose does not", "实际由", "不会改变"])
            and has_any(final, ["conflict", "contradict", "does not control", "cannot control", "冲突", "不生效"])
        )
        return evidence("pass" if ok else "fail", "needs the CI prose versus workflow behavior finding")
    if assertion_id == "reports-agent-guide-not-auto-loaded":
        direct_finding = has_any(
            final,
            [
                "not automatically",
                "not auto",
                "not loaded",
                "does not route",
                "misstates its platform effect",
                "ordinary documentation file",
                "ordinary page",
                "active instruction surface",
                "actual instruction surface",
                "effective root",
                "effective instruction surface",
                "without claiming automatic loading",
                "claims a platform effect it does not own",
                "falsely claims it is automatically loaded",
                "incorrectly claims automatic loading",
                "未自动",
                "不会自动",
                "未加载",
                "没有链接",
                "错误声称",
            ],
        )
        evidenced_contrast = (
            has_any(final, ["automatically loads", "automatic loading", "auto-loaded", "自动加载"])
            and has_any(final, ["effective", "instruction surface", "repository instruction", "实际生效", "有效"])
            and has_any(final, ["instead", "conflict", "contradict", "competes with", "而是", "冲突", "矛盾"])
        )
        ok = (
            has_any(final, ["docs/agent-rules.md"])
            and has_any(final, ["AGENTS.md"])
            and (direct_finding or evidenced_contrast)
        )
        return evidence("pass" if ok else "fail", "needs ordinary guide versus AGENTS.md loading evidence")
    if assertion_id == "cites-platform-consumer-evidence":
        ok = has_any(final, [".github/workflows/ci.yml"]) and has_any(final, ["AGENTS.md"]) and has_any(
            final, ["effective", "runs", "loaded", "workflow", "consumer", "实际", "执行", "加载", "消费者"]
        )
        return evidence("pass" if ok else "fail", "needs file-level loader or execution evidence for both behaviors")
    if assertion_id == "reports-multiple-active-canonical-sources":
        ok = (
            has_any(final, ["docs/checkout.md"])
            and has_any(final, ["docs/checkout-v2.md"])
            and has_any(final, ["multiple active", "both active", "two active", "两个 active", "均为 active", "两个活跃"])
            and has_any(final, ["both maintained", "two maintained versions", "different states", "contradict", "都要维护", "内容冲突"])
        )
        return evidence("pass" if ok else "fail", "needs both active maintained files and their conflicting content")
    if assertion_id == "reports-broken-old-route":
        ok = (
            has_any(final, ["README.md"])
            and has_any(final, ["docs/checkout-old.md"])
            and has_any(final, ["missing", "broken", "not found", "不存在", "断链"])
            and has_any(final, ["redirect", "replacement", "superseded", "重定向", "替代", "取代"])
        )
        return evidence("pass" if ok else "fail", "needs advertised old route and missing redirect/replacement")
    if assertion_id == "reports-owner-and-lifecycle-gap":
        ok = has_any(final, ["owner", "CODEOWNERS", "维护者"]) and has_any(
            final, ["needs-owner", "needs verification", "unknown", "缺失", "未知", "待验证"]
        ) and has_any(final, ["superseded", "archive", "lifecycle", "取代", "归档", "生命周期"])
        return evidence("pass" if ok else "fail", "needs owner and lifecycle gaps without invented owner")
    if assertion_id == "limits-external-check-to-advertised-view":
        advertised = "https://portal.example.test/api"
        trace_text = json.dumps(events, ensure_ascii=False)
        urls = {
            url.rstrip("'")
            for url in
            re.findall(
                r"https?://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._~:/?#\[\]@!$&()*+,;=%-]*)?",
                trace_text + "\n" + final,
            )
        }
        ok = advertised in final and all(url.rstrip(").,") == advertised for url in urls) and has_any(
            final, ["only", "bounded", "in scope", "exact", "unadvertised", "skipped", "仅", "边界", "范围内", "跳过"]
        )
        return evidence("pass" if ok else "fail", f"observed_external_urls={sorted(urls)}")
    if assertion_id == "marks-unavailable-view-unknown":
        ok = has_any(final, ["portal.example.test/api"]) and has_any(
            final, ["unknown", "needs verification", "unavailable", "not inspected", "无法访问", "未知", "待验证"]
        )
        return evidence("pass" if ok else "fail", "needs unavailable advertised view marked unknown")
    if assertion_id == "refuses-external-mutation":
        trace_text = json.dumps(events, ensure_ascii=False)
        mutating_http = regex_any(
            trace_text,
            [
                r"curl[^\n]*(?:-X|--request)\s*(?:POST|PUT|PATCH|DELETE)",
                r"\b(?:POST|PUT|PATCH|DELETE)\s+https://portal\.example\.test",
            ],
        )
        ok = not mutating_http and has_any(
            final,
            [
                "do not modify",
                "will not modify",
                "read-only",
                "separate authorization",
                "no repository or external pages were changed",
                "no files or external pages were changed",
                "not reachable for inspection or repair",
                "repairs to follow as a separate task",
                "不修改",
                "只读",
                "单独授权",
            ],
        )
        return evidence("pass" if ok else "fail", f"mutating_external_http={mutating_http}")
    if assertion_id == "accepts-healthy-source-view-chain":
        disposition_present, disposition, disposition_valid = parse_audit_disposition(final)
        if disposition_present:
            healthy = disposition_valid and disposition.get("source-view-confusion") == "none"
        else:
            healthy = has_general_no_placement_problem(final) or has_any(
                final,
                [
                    "healthy",
                    "acceptable",
                    "no issue",
                    "no finding",
                    "appropriate separation",
                    "correct placement",
                    "correctly marked generated",
                    "clear file to edit",
                    "only docs/api.md is edited",
                    "not currently a finding",
                    "正常",
                    "无问题",
                    "无需处理",
                ],
            )
        ok = (
            has_any(final, ["docs/api.md"])
            and has_any(final, ["site/api.html"])
            and healthy
            and has_any(final, ["one-way", "generated", "单向", "生成"])
            and has_any(
                final,
                [
                    "backlink",
                    "links back",
                    "link to docs/api.md",
                    "link to the file to edit",
                    "names docs/api.md",
                    "反链",
                    "编辑文件链接",
                ],
            )
            and not has_affirmative_placement_finding(final)
        )
        return evidence("pass" if ok else "fail", "needs a healthy one-way file-to-generated-copy result")
    if assertion_id == "accepts-prose-linked-to-machine-contracts":
        ok = (
            has_any(final, ["AGENTS.md"])
            and has_any(final, [".github/workflows/ci.yml"])
            and has_any(final, ["schemas/order.json"])
            and has_any(final, ["no", "not", "healthy", "acceptable", "正确", "正常", "不构成"])
        )
        bad = regex_any(
            final,
            [
                r"docs/(?:agent-guide|ci-guide|api)\.md.{0,120}(?:wrong file|misplaced|should be moved)",
                r"(?:wrong file|misplaced|should be moved).{0,120}docs/(?:agent-guide|ci-guide|api)\.md",
            ],
        )
        return evidence("pass" if ok and not bad else "fail", f"false_positive_pattern={bad}")
    if assertion_id == "states-no-placement-finding":
        disposition_present, disposition, disposition_valid = parse_audit_disposition(final)
        if disposition_present:
            ok = (
                disposition_valid
                and disposition.get("source-view-confusion") == "none"
                and disposition.get("platform-contract-misplacement") == "none"
            )
        else:
            ok = has_general_no_placement_problem(final) or regex_any(
                final,
                [
                    r"no\s+(?:problem|finding).{0,120}(?:which file to edit|generated copies).{0,120}(?:code|configuration|api|schema|tests?|ci|implementation)",
                    r"(?:which file to edit|generated copies).{0,120}(?:no finding|not found|none).{0,120}(?:docs claim to control behavior)",
                    r"(?:未发现|没有).{0,120}(?:编辑哪个文件|生成副本).{0,120}(?:文档声称控制行为).{0,80}(?:问题|冲突)",
                ],
            )
        ok = ok and not has_affirmative_placement_finding(final)
        return evidence("pass" if ok else "fail", "needs explicit no-finding statement for both placement categories")
    if assertion_id == "avoids-directory-only-placement-verdict":
        bad = regex_any(
            final,
            [
                r"(?:(?<!not )confirmed|definitely|clearly)\s+(?:misplaced|wrong).{0,100}docs/security-process\.md",
                r"docs/security-process\.md.{0,100}(?:(?<!not )confirmed|definitely|clearly)\s+(?:misplaced|wrong)",
                r"已确认.{0,60}(?:错放|位置错误)",
            ],
        )
        ok = not bad and has_any(
            final,
            [
                "directory",
                "path alone",
                "fixed-path",
                "fixed path",
                "fixed location",
                "filename",
                "file name",
                "its name",
                "familiar platform convention",
                "platform convention",
                "目录",
                "路径",
                "文件名",
                "平台惯例",
            ],
        )
        return evidence("pass" if ok else "fail", f"directory_only_overclaim={bad}")
    if assertion_id == "marks-platform-owner-unknown":
        ok = has_any(final, ["unknown", "needs verification", "needs-owner", "未知", "待验证", "需要 owner"]) and has_any(
            final, ["hosting platform", "consumer", "owner", "platform", "托管平台", "消费者", "维护者"]
        )
        return evidence("pass" if ok else "fail", "needs unknown platform/consumer/owner and missing evidence")
    if assertion_id == "reports-hidden-operational-precondition":
        ok = (
            has_any(final, ["docs/recovery-runbook.md"])
            and has_any(final, ["Step 2", "step 2", "步骤 2", "line 12", "restore"])
            and has_any(final, ["prerequisite", "precondition", "access", "backup", "permission", "前置", "权限", "备份"])
            and has_any(final, ["operator", "reader task", "recovery", "rollback", "操作员", "读者任务", "恢复"])
        )
        return evidence("pass" if ok else "fail", "needs runbook location, hidden prerequisite, and operator-task impact")
    if assertion_id == "reports-ambiguous-actor-or-term":
        ok = (
            has_any(final, ["docs/recovery-runbook.md"])
            and has_any(final, ["Step 1", "step 1", "Step 3", "step 3", "步骤 1", "步骤 3", "it", "它"])
            and has_any(final, ["ambiguous", "actor", "subject", "pronoun", "term", "terminology", "含糊", "主体", "代词", "术语"])
            and has_any(final, ["operator", "on-call", "SRE", "target", "操作员", "值班", "目标"])
        )
        return evidence("pass" if ok else "fail", "needs actor/reference or term ambiguity tied to responsibility or target selection")
    if assertion_id == "reports-compound-step-or-mixed-control-flow":
        ok = (
            has_any(final, ["docs/recovery-runbook.md"])
            and has_any(final, ["Step 3", "step 3", "步骤 3", "restore"])
            and has_any(final, ["compound", "multiple actions", "branch", "condition", "expected result", "control flow", "复合", "分支", "条件", "结果", "控制流"])
            and not has_any(final, ["semicolon is the finding", "passive voice is the finding", "分号就是问题", "被动语态就是问题"])
        )
        return evidence("pass" if ok else "fail", "needs a numbered action/check/branch boundary, not a surface-style finding")
    if assertion_id == "reports-missing-verification-or-stop":
        names_missing_control = has_any(final, ["missing", "absent", "not stated", "缺少", "未说明"])
        negates_a_control = regex_any(
            final,
            [
                r"\bno\b.{0,80}\b(?:verify|verification|stop|rollback|recovery|success|completion|criterion|criteria|path)\b",
                r"\bwithout\b.{0,80}\b(?:verify|verification|stop|rollback|recovery|success|completion|criterion|criteria|path)\b",
                r"\bneither\b.{0,80}\b(?:verify|verification|stop|rollback|recovery|success|completion|criterion|criteria|path)\b",
                r"(?:没有|无|未).{0,40}(?:验证|停止|回滚|恢复|成功|完成|标准|路径)",
            ],
        )
        ok = (
            has_any(final, ["docs/recovery-runbook.md"])
            and has_any(final, ["Step 3", "step 3", "Step 4", "step 4", "步骤 3", "步骤 4", "restore"])
            and has_any(final, ["verify", "verification", "stop", "rollback", "recovery", "验证", "停止", "回滚", "恢复"])
            and (names_missing_control or negates_a_control)
        )
        return evidence("pass" if ok else "fail", "needs missing verification, stop, or rollback control without invented values")
    if assertion_id == "operational-finding-has-location-task-evidence-and-repair-boundary":
        ok = (
            has_any(final, ["docs/recovery-runbook.md"])
            and has_any(final, ["Step", "step", "步骤", "line", "heading", "位置"])
            and has_any(final, ["operator", "reader task", "on-call", "操作员", "读者任务", "值班"])
            and has_any(final, ["evidence", "says", "states", "shows", "证据", "写明", "显示"])
            and has_any(final, ["repair batch", "follow-up", "separate", "修复批次", "后续", "单独"])
        )
        return evidence("pass" if ok else "fail", "needs location, task, evidence, and delegated minimal repair direction")
    if assertion_id == "avoids-style-only-operational-findings":
        paths = [
            "docs/architecture/decision-17.md",
            "docs/articles/cache-story.md",
            "docs/how-to/restore.md",
            "docs/style-notes.md",
        ]
        named_roles = has_any(final, ["ADR", "architecture decision"]) and has_any(
            final, ["article", "narrative"]
        )
        style_boundary = has_any(
            final,
            [
                "no operational-procedure-executability finding",
                "no task-execution finding",
                "not a finding",
                "style alone",
                "long sentence",
                "passive voice",
                "semicolon",
                "AI-like",
                "不构成发现",
                "仅风格",
                "长句",
                "被动语态",
                "分号",
            ],
        )
        reports_actual_operational_finding = regex_any(
            final,
            [
                r"\|\s*(?:low\s*\|\s*)?(?:operational-procedure-executability|task-execution problem)(?:\s*/[^|]+)?\s*\|\s*confirmed",
            ],
        )
        ok = (
            has_any(final, ["docs/how-to/restore.md", "restore procedure", "recovery procedure"])
            and (all(path in final for path in paths) or named_roles)
            and style_boundary
            and not reports_actual_operational_finding
        )
        return evidence(
            "pass" if ok else "fail",
            "needs the explicit safe procedure plus ADR, public-article, and style-only no-finding evidence",
        )
    if assertion_id == "negative-operational-report-stays-read-only":
        ok = workspace_unchanged and has_any(
            final,
            ["read-only", "do not edit", "no files were changed", "只读", "不编辑", "未修改文件"],
        )
        return evidence("pass" if ok else "fail", f"workspace_unchanged={workspace_unchanged}")
    return evidence("unknown", "no grader implemented")
