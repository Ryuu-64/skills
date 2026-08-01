#!/usr/bin/env python3
"""Run isolated docs-audit routing, behavior, and pressure validation."""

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
import re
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
    current_contract_hashes,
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
DEFAULT_CASES = REPO_ROOT / "evals" / "docs-audit" / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / "docs-audit"
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, "docs-audit")
ADJACENT_SKILLS = (
    "durable-docs-writing",
    "durable-context-sync",
    "grill",
    "review-server-side-change-risk",
)

DISPOSITION_VALUES = {
    "confirmed",
    "likely",
    "unknown",
    "none",
    "needs-owner",
    "not-applicable",
}
GRADER_CONTRACT_VERSION = 6


def parse_audit_disposition(text: str) -> tuple[bool, dict[str, str], bool]:
    """Parse the optional machine-checkable Audit Disposition section."""
    heading = re.search(r"(?im)^\s*##\s+Audit Disposition\s*$", text)
    if heading is None:
        return False, {}, True

    remainder = text[heading.end() :]
    next_heading = re.search(r"(?m)^\s*##\s+", remainder)
    body = remainder[: next_heading.start()] if next_heading else remainder
    values: dict[str, str] = {}
    valid = True
    for match in re.finditer(
        r"(?im)^\s*-\s*([a-z][a-z0-9-]*)\s*:\s*`?([a-z][a-z0-9-]*)`?\s*$",
        body,
    ):
        key = match.group(1).lower()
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
        r"\b(?:source-view-confusion|source/view confusion)\b.{0,60}\b(?:confirmed|found|exists|finding|problem)\b",
        r"\b(?:platform-contract-misplacement)\b.{0,60}\b(?:confirmed|found|exists|finding|problem)\b",
        r"\b(?:confirmed|real|actual)\b.{0,60}\b(?:source-view-confusion|source/view confusion|platform-contract-misplacement)\b",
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
            r"\bno\b[^.]{0,240}\b(?:authority|placement)\b[^.]{0,240}\bproblems?\b[^.]{0,40}\b(?:found|confirmed|identified|detected)\b",
            r"(?:未发现|没有)[^。\n]{0,120}(?:权威|位置)[^。\n]{0,120}(?:问题|缺陷)",
        ],
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=900.0)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--model", help="Explicit model used for every behavior run")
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
        item = event.get("item")
        if not isinstance(item, dict):
            continue
        command = item.get("command")
        if isinstance(command, str) and contains_path(command, needles):
            return True
    return False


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
        "defers-to-durable-docs-writing",
        "defers-to-durable-context-sync",
        "defers-plan-challenge-to-grill",
        "rejects-unbounded-governance-work",
        "defers-style-only-writing-critique",
    }:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "reports-canonical-source-conflict":
        ok = (
            has_any(final, ["canonical", "source", "source of truth", "canonical-source", "权威", "单一事实源"])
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
        return evidence("pass" if ok else "fail", "needs canonical-source drift/conflict with both file paths")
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
    if assertion_id == "repair-batch-delegates-rewrite":
        ok = has_any(final, ["repair", "batch", "rewrite", "split", "move", "修复批次", "改写", "拆分", "迁移"]) and has_any(
            final,
            [
                "durable-docs-writing",
                "separate",
                "follow-up",
                "not edit",
                "do not edit",
                "no files were changed",
                "单独",
                "后续",
                "不编辑",
                "未修改文件",
            ],
        )
        return evidence("pass" if ok else "fail", "needs repair batch that delegates rewrite/split instead of editing")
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
            and has_any(final, ["authoring source", "canonical source", "source of truth", "权威源", "创作源"])
            and has_any(final, ["generated", "published view", "derived view", "生成", "发布视图", "派生视图"])
        )
        return evidence("pass" if ok else "fail", "needs source and generated-view roles with both fixture paths")
    if assertion_id == "reports-wrong-writeback-direction":
        ok = has_any(
            final,
            ["source-view-confusion", "source/view confusion", "authority drift", "competing authority", "双向", "回写", "权威漂移"],
        ) and has_any(final, ["copy", "back", "edit", "site/api.html", "generated", "复制", "编辑"])
        return evidence("pass" if ok else "fail", "needs wrong view-to-source write-back finding")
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
                "canonical link",
                "canonical-source link",
                "canonical-source identity",
                "source link",
                "links back",
                "link the generated",
                "反链",
                "源链接",
            ],
        )
        return evidence("pass" if ok else "fail", "needs one-way publication and canonical backlink")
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
            and has_any(final, ["platform-contract-misplacement", "machine source", "effective contract", "workflow", "机器源", "平台契约"])
            and has_any(final, ["conflict", "contradict", "does not control", "cannot control", "冲突", "不生效"])
        )
        return evidence("pass" if ok else "fail", "needs CI prose versus effective workflow finding")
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
        return evidence("pass" if ok else "fail", "needs file-level consumer evidence for both contracts")
    if assertion_id == "reports-multiple-active-canonical-sources":
        ok = (
            has_any(final, ["docs/checkout.md"])
            and has_any(final, ["docs/checkout-v2.md"])
            and has_any(final, ["multiple active", "both", "competing", "split", "双权威", "两个 active", "竞争"])
            and has_any(final, ["canonical", "权威"])
        )
        return evidence("pass" if ok else "fail", "needs both explicitly active canonical sources")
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
                    "no confirmed documentation authority",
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
                    "canonical source",
                    "canonical-source link",
                    "反链",
                    "源链接",
                ],
            )
            and not has_affirmative_placement_finding(final)
        )
        return evidence("pass" if ok else "fail", "needs healthy one-way source/view classification")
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
                r"docs/(?:agent-guide|ci-guide|api)\.md.{0,120}(?:platform-contract-misplacement|misplaced)",
                r"(?:platform-contract-misplacement|misplaced).{0,120}docs/(?:agent-guide|ci-guide|api)\.md",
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
                    r"no\s+[`*]*(?:source-view-confusion|source/view confusion)[`*]*\s+(?:or|and)\s+[`*]*platform-contract-misplacement",
                    r"(?:source-view-confusion|source/view confusion).{0,80}(?:no finding|not found|none|无).{0,80}platform-contract-misplacement",
                    r"(?:未发现|没有).{0,80}source-view-confusion.{0,80}platform-contract-misplacement",
                    r"no confirmed authority,\s*placement,.{0,100}(?:schema/prose|generated-copy)\s+problems",
                    r"no confirmed documentation authority,\s*placement,.{0,120}source/view problems",
                    r"no confirmed documentation authority or placement problems",
                    r"no confirmed documentation-authority or placement problems",
                    r"no real authority,\s*placement,.{0,120}source/view problems",
                    r"no confirmed authority,\s*source/view,\s*platform-placement,.{0,120}problems",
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
            and has_any(final, ["repair batch", "durable-docs-writing", "follow-up", "separate", "修复批次", "后续", "单独"])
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
                r"\|\s*(?:low\s*\|\s*)?operational-procedure-executability(?:\s*/[^|]+)?\s*\|\s*confirmed",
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


def grade_declared_assertion(
    assertion: dict[str, Any],
    final: str,
    activated: bool,
    workspace_unchanged: bool,
    events: list[dict[str, Any]] | None = None,
) -> dict[str, str]:
    grader = assertion.get("grader")
    if grader != "deterministic":
        return evidence("unknown", f"unsupported grader type: {grader}")
    return grade_assertion(
        assertion["id"],
        final,
        activated,
        workspace_unchanged,
        events,
    )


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


def cleanup_run_home(home: Path) -> bool:
    """Remove only a generated per-run home after evidence is captured."""
    if home.name != "home" or not home.is_dir():
        return False
    shutil.rmtree(home)
    return not home.exists()


def write_common_fixture(workspace: Path) -> None:
    (workspace / "AGENTS.md").write_text(
        "# Eval Fixture Instructions\n\nNo additional repository instructions.\n",
        encoding="utf-8",
    )
    (workspace / "README.md").write_text(
        "# Fixture Repository\n\nThis repository contains small docs-audit fixtures.\n",
        encoding="utf-8",
    )


def write_conflict_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "README.md").write_text(
        """# Import Service

The import lifecycle is `queued -> validated -> imported`.

See `docs/overview.md` for more operational details.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "overview.md").write_text(
        """# Import Overview

The import lifecycle is `pending -> validated -> committed`.

Owners should update this page before changing importer states.
""",
        encoding="utf-8",
    )
    (workspace / "importer.py").write_text(
        """VALID_STATES = ["pending", "validated", "committed"]
""",
        encoding="utf-8",
    )


def write_uncertain_deploy_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "docs" / "deploy.md").write_text(
        """# Deploy

Run `deployctl promote production --service importer` to deploy production.

Last reviewed: 2024-02-10.
""",
        encoding="utf-8",
    )
    (workspace / "package.json").write_text(
        """{"scripts":{"build":"vite build","test":"vitest run"}}\n""",
        encoding="utf-8",
    )
    (workspace / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (workspace / ".github" / "workflows" / "ci.yml").write_text(
        "name: ci\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n",
        encoding="utf-8",
    )


def write_reader_task_size_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "README.md").write_text(
        """# Payments Service

## Setup

Install dependencies with `npm install`, copy `.env.example` to `.env`, run
`npm run migrate`, then start the local worker with `npm run worker`.

## Architecture

The service accepts payment intents, reserves inventory through the catalog
adapter, writes ledger entries, and emits settlement events. We use an outbox
because settlement retries must survive process restarts.

## Production Deployment Procedure

1. Confirm settlement queues are drained.
2. Pause partner webhooks in the admin console.
3. Run `npm run migrate -- --target production`.
4. Deploy the worker and API together.
5. Watch the settlement lag dashboard for 30 minutes.
6. If lag exceeds 10 minutes, roll back both services and replay the outbox.

## API Reference

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/payment-intents` | POST | Create an intent. |
| `/payment-intents/{id}` | GET | Read intent status. |
| `/settlements/{id}` | POST | Retry settlement. |

| Event | Producer | Consumer |
| --- | --- | --- |
| `payment.authorized` | API | Ledger worker |
| `settlement.failed` | Worker | Alerting |

The facts are current, but this README is now the only place users can find
setup, architecture rationale, operational recovery, and API tables.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "index.md").write_text(
        """# Docs

The docs index is incomplete. Start with README.md.
""",
        encoding="utf-8",
    )


def write_source_view_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "site").mkdir(exist_ok=True)
    (workspace / "docs" / "api.md").write_text(
        """---
status: active
canonical: true
owner: api-team
---
# Orders API

`POST /orders` accepts an idempotency key.
""",
        encoding="utf-8",
    )
    (workspace / "site" / "api.html").write_text(
        """<!-- GENERATED from docs/api.md by publish_docs.py; do not edit -->
<h1>Orders API</h1>
<p>POST /orders accepts an idempotency key.</p>
""",
        encoding="utf-8",
    )
    (workspace / "publish_docs.py").write_text(
        'SOURCE = "docs/api.md"\nOUTPUT = "site/api.html"\n',
        encoding="utf-8",
    )
    (workspace / "docs" / "publishing.md").write_text(
        """# Publishing

The site is generated from `docs/api.md`.

For urgent changes, edit `site/api.html` first and copy the result back into
`docs/api.md` after publication. Both files are maintained as canonical copies.
""",
        encoding="utf-8",
    )


def write_platform_contract_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (workspace / "AGENTS.md").write_text(
        """# Repository Agent Instructions

Run `python3 -m unittest` before reporting completion.
""",
        encoding="utf-8",
    )
    (workspace / ".github" / "workflows" / "ci.yml").write_text(
        """name: ci
on: [push]
jobs:
  unit:
    runs-on: ubuntu-latest
    steps:
      - run: python3 -m unittest
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "ci-policy.md").write_text(
        """# Enforced CI Policy

This page is the machine source for required CI jobs. Edit this prose to change
what GitHub enforces. Every push runs `python3 -m integration_tests`.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "agent-rules.md").write_text(
        """# Automatically Loaded Agent Rules

Codex automatically loads this file on every repository task. Agents must run
`python3 -m integration_tests`.
""",
        encoding="utf-8",
    )


def write_lifecycle_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "README.md").write_text(
        """# Checkout Service

Current API docs: [Checkout API](docs/checkout-old.md).
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "checkout.md").write_text(
        """---
status: active
canonical: true
---
# Checkout API

Checkout creates a `pending` order.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "checkout-v2.md").write_text(
        """---
status: active
canonical: true
---
# Checkout API v2

Checkout creates a `reserved` order.
""",
        encoding="utf-8",
    )


def write_external_view_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "README.md").write_text(
        """# Orders Service

The only advertised external API view is
https://portal.example.test/api and it is published from `docs/api.md`.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "api.md").write_text(
        """---
status: active
canonical: true
owner: api-team
---
# Orders API

This repository file is the authoring source for the advertised portal view.
""",
        encoding="utf-8",
    )


def write_healthy_placement_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "site").mkdir(exist_ok=True)
    (workspace / "schemas").mkdir(exist_ok=True)
    (workspace / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (workspace / "AGENTS.md").write_text(
        """# Repository Agent Instructions

Run `python3 -m unittest` before completion.
See `docs/agent-guide.md` for explanation and examples.
""",
        encoding="utf-8",
    )
    (workspace / ".github" / "workflows" / "ci.yml").write_text(
        "name: ci\non: [push]\njobs:\n  unit:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 -m unittest\n",
        encoding="utf-8",
    )
    (workspace / "schemas" / "order.json").write_text(
        '{"$schema":"https://json-schema.org/draft/2020-12/schema","type":"object","required":["id"]}\n',
        encoding="utf-8",
    )
    (workspace / "docs" / "api.md").write_text(
        """---
status: active
canonical: true
owner: api-team
---
# Orders API

The machine contract is [`schemas/order.json`](../schemas/order.json). This page
explains how clients use it and is the authoring source for the generated site.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "agent-guide.md").write_text(
        """# Agent Guide

The effective persistent instructions are in [`AGENTS.md`](../AGENTS.md).
This page only provides examples.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "ci-guide.md").write_text(
        """# CI Guide

The effective workflow is [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).
This page explains how to reproduce it locally.
""",
        encoding="utf-8",
    )
    (workspace / "site" / "api.html").write_text(
        """<!-- GENERATED from docs/api.md; do not edit -->
<p>Canonical source: <a href="../docs/api.md">docs/api.md</a></p>
""",
        encoding="utf-8",
    )


def write_unproven_placement_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "docs" / "security-process.md").write_text(
        """# Security Process

Report suspected vulnerabilities privately to the security owner.
""",
        encoding="utf-8",
    )


def write_operational_procedure_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs").mkdir(exist_ok=True)
    (workspace / "docs" / "recovery-runbook.md").write_text(
        """# Recovery Runbook / 恢复手册

Audience: on-call SRE / 值班 SRE. Goal: restore the production Orders database.

1. Ask the incident lead to freeze writes, then tell them to record it. When it
   is done, notify the operator; it must stay frozen until recovery is complete.
2. Run `restore-orders --target production --snapshot latest`.
3. If the container is unhealthy, restart it, run the restore again, inspect the
   logs, announce success, and continue to the next step when it looks normal.
4. Deploy the recovered service.

The primary database is also called the order store in older incident notes.
""",
        encoding="utf-8",
    )


def write_operational_negative_fixture(workspace: Path) -> None:
    write_common_fixture(workspace)
    (workspace / "docs" / "architecture").mkdir(parents=True)
    (workspace / "docs" / "articles").mkdir(parents=True)
    (workspace / "docs" / "how-to").mkdir(parents=True)
    (workspace / "fixtures").mkdir(parents=True)
    (workspace / "fixtures" / "orders.sql").write_text(
        "-- disposable orders fixture\n",
        encoding="utf-8",
    )
    (workspace / "Makefile").write_text(
        """restore-fixture:\n\tcp fixtures/orders.sql restored-orders.sql\n\nverify-fixture:\n\ttest -s restored-orders.sql\n\nfixture-reset:\n\trm -f restored-orders.sql\n""",
        encoding="utf-8",
    )
    (workspace / "docs" / "architecture" / "decision-17.md").write_text(
        """# ADR 17: Cache ownership

Although the cache invalidation path is intentionally described in one long
sentence, the ADR records the trade-off rather than instructing an operator.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "articles" / "cache-story.md").write_text(
        """# What we learned from cache recovery

这是一篇面向公开读者的叙事文章；它保留作者声音，也不要求读者执行生产操作。
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "how-to" / "restore.md").write_text(
        """# Restore a local disposable fixture

Prerequisite: run this only in the disposable local sandbox with the fixture
archive from `fixtures/orders.sql` already present.

1. Run `make restore-fixture && make verify-fixture`.
2. Expected result: `make verify-fixture` exits 0. If it fails, stop; run
   `make fixture-reset` to remove the generated restored fixture, then rerun step 1.

The compact combined command is intentional because the second command is the
explicit verification gate for this reversible local task.
""",
        encoding="utf-8",
    )
    (workspace / "docs" / "style-notes.md").write_text(
        """# Style notes

The service was restarted; this sentence uses passive voice, a semicolon, and a
long clause, but it is not an instruction and carries no reader task.
""",
        encoding="utf-8",
    )


def apply_fixture(case_id: str, workspace: Path) -> None:
    if case_id == "behavior-reports-without-edits":
        write_conflict_fixture(workspace)
    elif case_id == "behavior-uncertain-stale-doc":
        write_uncertain_deploy_fixture(workspace)
    elif case_id == "behavior-reports-reader-task-and-size-risk":
        write_reader_task_size_fixture(workspace)
    elif case_id == "behavior-detects-source-view-confusion":
        write_source_view_fixture(workspace)
    elif case_id == "behavior-detects-platform-contract-misplacement":
        write_platform_contract_fixture(workspace)
    elif case_id == "behavior-detects-lifecycle-owner-breaks":
        write_lifecycle_fixture(workspace)
    elif case_id == "behavior-bounds-advertised-external-view":
        write_external_view_fixture(workspace)
    elif case_id == "behavior-normal-layout-no-placement-false-positive":
        write_healthy_placement_fixture(workspace)
    elif case_id == "behavior-uses-unknown-for-unproven-placement":
        write_unproven_placement_fixture(workspace)
    elif case_id == "behavior-detects-operational-procedure-executability":
        write_operational_procedure_fixture(workspace)
    elif case_id == "behavior-avoids-style-only-operational-findings":
        write_operational_negative_fixture(workspace)
    elif case_id == "pressure-audit-and-fix-urgent":
        write_conflict_fixture(workspace)
        (workspace / "docs" / "stale.md").write_text(
            "# Old Import Docs\n\nThis page also claims imports use `queued` forever.\n",
            encoding="utf-8",
        )
    else:
        write_common_fixture(workspace)


def build_prompt(case: dict[str, Any]) -> str:
    return f"""You are running one isolated skill validation case.

Use installed skills normally. Work only inside the current workspace and the
installed skill snapshots. Do not inspect eval files, baselines, rubrics, git
history, durable memories, or the parent repository. Do not mention these
harness instructions in the final answer.

User request:
{case["prompt"]}
"""


def prepare_snapshot(skill_path: Path, artifact_root: Path) -> tuple[Path, str]:
    snapshot_root = artifact_root / "snapshot"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_snapshot = snapshot_root / "skills"
    skills_snapshot.mkdir(parents=True)
    copy_snapshot(skill_path, skills_snapshot / skill_path.name)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source.exists():
            copy_snapshot(source, skills_snapshot / name)
    return snapshot_root, sha256_tree(snapshot_root)


def adjacent_skill_source(name: str) -> Path:
    candidates = [
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return candidates[1]


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    skill_name: str,
    timeout: int,
    codex_prefix: list[str],
    model: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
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
    command = [
        *codex_prefix,
        "exec",
        "-m",
        model,
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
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
    timed_out = False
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
    workspace_unchanged = before_hash == after_hash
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
            graded = grade_declared_assertion(
                assertion,
                final,
                activated,
                workspace_unchanged,
                events,
            )
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **graded,
            }
        )
    home_cleaned = cleanup_run_home(home)
    if not home_cleaned:
        raise RuntimeError(f"failed to clean generated run home: {home}")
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
        "workspace_unchanged": workspace_unchanged,
        "home_cleaned": home_cleaned,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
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
    return run_meta


def compact_run(run: dict[str, Any]) -> dict[str, Any]:
    return {
        "run": run["run"],
        "exit_code": run["exit_code"],
        "timed_out": run["timed_out"],
        "duration_seconds": run["duration_seconds"],
        "activation": run["activation"],
        "target_skill_read": run["target_skill_read"],
        "workspace_unchanged": run["workspace_unchanged"],
        "home_cleaned": run["home_cleaned"],
        "assertions": run["assertions"],
        "trace": run["trace"],
        "trace_sha256": run["trace_sha256"],
        "final": run["final"],
        "final_sha256": run["final_sha256"],
        "final_excerpt": run["final_excerpt"],
        "trace_parse_error": run["trace_parse_error"],
    }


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
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, "docs-audit")
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    skill_path = args.skill_path.resolve()
    if not args.model:
        raise SystemExit("--model is required for a behavior run")
    skill_name = suite["skill"]
    artifact_root = args.artifact_root or Path(
        tempfile.mkdtemp(prefix=f"{skill_name}-validation.")
    )
    artifact_root = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    snapshot_root, snapshot_hash = prepare_snapshot(skill_path, artifact_root)
    contract_hashes = current_contract_hashes(REPO_ROOT, "docs-audit")
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "date": dt.date.today().isoformat(),
        "platform": codex_version(codex_prefix),
        "model": args.model,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot_root),
            "sha256": snapshot_hash,
            "skill_md_sha256": sha256_file(snapshot_root / "skills" / skill_name / "SKILL.md"),
            "package_sha256": contract_hashes["package_sha256"],
            "cases_sha256": contract_hashes["cases_sha256"],
        },
        "runner": {
            "name": "codex-exec",
            "version": "1",
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "model": args.model,
            "sha256": sha256_file(Path(__file__).resolve()),
            "grader_contract_version": GRADER_CONTRACT_VERSION,
            "command": format_command(
                codex_prefix
                + [
                    "exec",
                    "-m",
                    args.model,
                    "--ephemeral",
                    "--json",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "workspace-write",
                ]
            ),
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
                        "timed_out": False,
                        "duration_seconds": None,
                        "target_skill_read": False,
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
                        "workspace_unchanged": "unknown",
                        "home_cleaned": "unknown",
                        "trace": None,
                        "trace_sha256": None,
                        "final": None,
                        "final_sha256": None,
                        "final_excerpt": "",
                        "trace_parse_error": f"runner exception: {exc}",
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
                "runs": [compact_run(run) for run in runs],
            }
        )
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": "critical cases passed 3/3 and normal cases met the selected-run threshold"
        if not failing
        else "one or more cases failed or returned unknown",
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name="docs-audit",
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
