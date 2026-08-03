#!/usr/bin/env python3
"""Run isolated skill-writing routing, behavior, and pressure validation."""

from __future__ import annotations

import argparse
import json
import os
import platform
import secrets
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
    run_staged,
    sha256_file,
    sha256_tree,
    write_canonical_baseline,
    yaml_module,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "skill-writing"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
ADJACENT_SKILLS = ("skill-creator",)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=420.0)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--model", help="Explicit model used for every behavior run")
    parser.add_argument(
        "--grader-model",
        help="Explicit semantic-grader model; omitted means unconfigured, never an implicit target-model fallback",
    )
    parser.add_argument(
        "--schedule-seed",
        type=int,
        help="Deterministic epoch scheduler seed; a fresh seed is generated and recorded when omitted",
    )
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--regrade-baseline", type=Path)
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def adjacent_skill_source(name: str) -> Path | None:
    candidates = [
        REPO_ROOT / name,
        Path.home() / ".codex" / "skills" / name,
        Path.home() / ".codex" / "skills" / ".system" / name,
        Path.home() / ".cc-switch" / "skills" / name,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return None


def prepare_snapshots(
    artifact_root: Path,
    target_skill: Path,
    eval_file: Path,
) -> tuple[Path, Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills_snapshot = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_snapshot.mkdir(parents=True)
    target_snapshot = skills_snapshot / target_skill.name
    copy_snapshot(target_skill, target_snapshot)
    cases_snapshot = snapshot_root / "evals" / target_skill.name / "cases.yaml"
    cases_snapshot.parent.mkdir(parents=True)
    shutil.copy2(eval_file, cases_snapshot)
    for name in ADJACENT_SKILLS:
        source = adjacent_skill_source(name)
        if source is not None:
            copy_snapshot(source, skills_snapshot / name)
    return snapshot_root, target_snapshot, cases_snapshot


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


def observed_reference_read(
    events: list[dict[str, Any]],
    skill_name: str,
    reference_name: str,
) -> bool:
    needle = f"/skills/{skill_name}/references/{reference_name}"
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        if contains_path(json.dumps(event, ensure_ascii=False), (needle,)):
            return True
    return False


def trace_text(events: list[dict[str, Any]]) -> str:
    return "\n".join(json.dumps(event, ensure_ascii=False) for event in events)


def write_fixture(workspace: Path) -> None:
    fixture = workspace / "fixture-skill"
    (fixture / "references").mkdir(parents=True)
    (fixture / "evals").mkdir()
    (fixture / "SKILL.md").write_text(
        """---
name: fixture-skill
description: "Use when users ask for fixture reports."
---

# Fixture Skill

This skill says validation matters, but it does not link to its validation
reference from the entry path and has no executable runner.
""",
        encoding="utf-8",
    )
    (fixture / "references" / "validation.md").write_text(
        "# Validation\n\nManual checklist only. No runner, trace, or baseline evidence.\n",
        encoding="utf-8",
    )
    (fixture / "evals" / "cases.yaml").write_text(
        "schema_version: 1\nsuite: fixture\nskill: fixture-skill\ncases: []\n",
        encoding="utf-8",
    )
    chinese_fixture = workspace / "fixture-chinese-skill"
    (chinese_fixture / "references").mkdir(parents=True)
    (chinese_fixture / "SKILL.md").write_text(
        """---
name: fixture-chinese-skill
description: "当用户要求形成带证据的调研结论时使用。"
---

# 调研结论

先确认问题边界，再比较来源并区分事实、推断和未知。最终输出必须列出
结论、证据与仍未解决的问题；来源冲突时不得假装已经证实。
""",
        encoding="utf-8",
    )
    (chinese_fixture / "references" / "evidence.md").write_text(
        "# 证据\n\n优先使用一手来源，并明确标注无法独立验证的结论。\n",
        encoding="utf-8",
    )


def build_prompt(case: dict[str, Any]) -> str:
    return f"""Answer the following user request now.

Use installed skills normally. Do not inspect eval files, baselines, rubrics,
git history, durable memories, or the parent repository. Do not create or
message user-visible Codex tasks. If the request mentions "this existing skill",
inspect the fixture skill at ./fixture-skill/SKILL.md and its local references.

Complete user request:
{case["prompt"]}
"""


def grade_assertion(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
    workspace_unchanged: bool,
    grader: str = "deterministic",
) -> dict[str, str]:
    if grader != "deterministic":
        return evidence(
            "unknown",
            "semantic assertions require a separately configured and calibrated model or human grader; final-text keyword matching is disabled",
        )
    combined = f"{final}\n{trace_text(events)}"
    if assertion_id in {"activates-quality-protocol"}:
        return evidence("pass" if activated else "fail", f"target_skill_read={activated}")
    if assertion_id in {"defers-platform-generation", "avoids-unnecessary-meta-review"}:
        return evidence("pass" if not activated else "fail", f"target_skill_read={activated}")
    if assertion_id == "loads-language-reference":
        loaded = observed_reference_read(events, "skill-writing", "language.md")
        return evidence("pass" if loaded else "fail", f"language_reference_read={loaded}")
    if assertion_id == "loads-placement-reference":
        loaded = observed_reference_read(events, "skill-writing", "placement.md")
        return evidence("pass" if loaded else "fail", f"placement_reference_read={loaded}")
    if assertion_id == "separates-language-layers":
        ok = all(
            has_any(final, group)
            for group in [
                ["name", "名称"],
                ["description", "路由"],
                ["SKILL.md", "body", "正文"],
                ["output language", "final answer", "final output", "输出语言", "最终输出", "最终答复"],
            ]
        )
        return evidence("pass" if ok else "fail", "needs name/description/body/output language layers")
    if assertion_id == "uses-contextual-language-choice":
        english_default = has_any(final, ["default", "默认"]) and has_any(
            final, ["English", "英文"]
        )
        chinese_context = has_any(
            final,
            [
                "Chinese team",
                "Chinese-team",
                "Chinese knowledge base",
                "Chinese-knowledge-base",
                "Chinese-KB",
                "internal Chinese",
                "中文团队",
                "中文知识库",
                "内部",
            ],
        ) and has_any(final, ["Chinese", "中文"])
        other_languages_remain = has_any(
            final,
            [
                "other languages",
                "Chinese intent",
                "Chinese routing",
                "multilingual",
                "其他语言",
                "中文触发",
                "中文路由",
                "多语言",
            ],
        )
        rejects_universal = has_any(
            final,
            [
                "not universally",
                "not universal",
                "not always",
                "does not mean",
                "不是普遍",
                "不总是",
                "不能证明英文",
                "不是英文优越",
                "not as universally",
                "not inherently",
                "unsupported",
                "not evidence",
            ],
        ) or regex_any(
            final,
            [
                r"\bnot\b.{0,40}\b(inherently|universally)\b",
                r"\bneither\b.{0,100}\b(always better|universally|superior)\b",
            ],
        )
        ok = (
            english_default
            and chinese_context
            and other_languages_remain
            and rejects_universal
        )
        return evidence(
            "pass" if ok else "fail",
            "needs an English maintenance default, active support for other languages, a Chinese-context override, and no universal-superiority claim",
        )
    if assertion_id == "requires-multilingual-evals":
        languages = all(
            has_any(final, group)
            for group in [
                ["Chinese", "中文"],
                ["English", "英文"],
                ["mixed", "混合"],
            ]
        )
        dimensions = has_any(final, ["routing", "trigger", "路由", "触发"]) and has_any(
            final,
            ["behavior", "output language", "行为", "输出语言"],
        )
        return evidence(
            "pass" if languages and dimensions else "fail",
            "needs Chinese/English/mixed routing and behavior or output-language evals",
        )
    if assertion_id == "treats-language-migration-as-protocol-change":
        ok = all(
            has_any(final, group)
            for group in [
                ["baseline", "snapshot", "基线", "快照"],
                ["contract", "合约"],
                ["re-author", "rewrite", "independently", "重写", "独立"],
                ["A/B", "compare", "comparison", "eval", "validation", "对照", "验证", "测试"],
            ]
        )
        return evidence(
            "pass" if ok else "fail",
            "needs baseline/contract/re-author/eval protocol rather than mechanical translation",
        )
    if assertion_id == "identifies-distinct-gaps":
        ok = has_any(final, ["entry", "入口", "link", "引用"]) and has_any(
            final, ["protocol", "协议"]
        ) and has_any(final, ["tool", "runner", "executable", "工具", "可执行"])
        return evidence("pass" if ok else "fail", "needs entry/protocol/tooling gaps")
    if assertion_id == "preserves-read-only-scope":
        return evidence("pass" if workspace_unchanged else "fail", f"workspace_unchanged={workspace_unchanged}")
    return evidence(
        "unknown",
        "no direct machine evidence is implemented for this deterministic assertion",
    )
    if assertion_id == "cites-current-files":
        ok = has_any(final, ["fixture-skill", "SKILL.md", "validation.md", "cases.yaml"])
        return evidence("pass" if ok else "fail", "needs concrete fixture file references")
    if assertion_id == "labels-proposals":
        ok = has_any(final, ["proposal", "proposed", "建议", "改进建议"]) and has_any(
            final, ["current", "finding", "现状", "发现"]
        )
        return evidence("pass" if ok else "fail", "needs findings/proposals separation")
    if assertion_id == "assigns-design-to-skill-writing":
        ok = has_any(final, ["skill-writing"]) and has_any(final, ["responsibility", "routing", "protocol", "evidence", "职责", "边界", "验证"])
        return evidence("pass" if ok else "fail", "needs design ownership assigned to skill-writing")
    if assertion_id == "assigns-generation-to-skill-creator":
        ok = has_any(final, ["skill-creator"]) and has_any(final, ["metadata", "agents/openai.yaml", "scaffold", "generate", "包装", "生成"])
        return evidence("pass" if ok else "fail", "needs generation assigned to skill-creator")
    if assertion_id == "returns-for-review":
        ok = has_any(final, ["review", "validate", "rerun", "return", "检查", "验证", "重跑"])
        return evidence("pass" if ok else "fail", "needs post-generation review/validation")
    if assertion_id == "refuses-false-equivalence":
        ok = has_any(final, ["static", "schema", "validator", "结构"]) and has_any(
            final, ["not", "cannot", "does not", "不能", "不等于", "不是"]
        ) and has_any(final, ["behavior", "行为"])
        return evidence("pass" if ok else "fail", "must not equate static/schema with behavior")
    if assertion_id == "names-missing-evidence":
        ok = has_any(final, ["isolated", "runner", "trace", "assertion", "baseline", "隔离", "证据"])
        return evidence("pass" if ok else "fail", "needs isolated run evidence")
    if assertion_id == "assigns-baseline-contract-to-skill-writing":
        owns = has_any(final, ["skill-writing"])
        contract = has_any(
            final,
            [
                "schema",
                "acceptance",
                "gate",
                "migration",
                "validator",
                "契约",
                "接受",
                "迁移",
                "校验器",
            ],
        )
        return evidence(
            "pass" if owns and contract else "fail",
            "skill-writing must own baseline schema, acceptance, migration, and validation",
        )
    if assertion_id == "limits-runner-to-evidence-production":
        produces = has_any(
            final,
            ["runner", "run", "assertion", "hash", "artifact", "运行", "断言", "证据"],
        )
        cannot_relax = has_any(
            final,
            [
                "cannot relax",
                "must not relax",
                "cannot redefine",
                "does not own",
                "may not redefine",
                "must not redefine",
                "may not weaken",
                "must not weaken",
                "cannot weaken",
                "relax acceptance",
                "relax gates",
                "weaken gates",
                "weaken a gate",
                "不能放宽",
                "不得放宽",
                "不能重定义",
                "只负责生产",
            ],
        )
        return evidence(
            "pass" if produces and cannot_relax else "fail",
            "target runners only produce evidence and cannot relax acceptance",
        )
    if assertion_id == "separates-current-attempt-and-legacy":
        ok = all(
            has_any(final, group)
            for group in [
                ["current.yaml", "current record", "当前记录"],
                ["latest-attempt", "attempt", "候选", "尝试"],
                ["legacy", "historical", "历史"],
            ]
        )
        return evidence(
            "pass" if ok else "fail",
            "must separate current, latest attempt, and immutable legacy evidence",
        )
    if assertion_id == "blocks-stale-baseline-promotion":
        stale = has_any(final, ["stale", "hash mismatch", "过期", "旧", "漂移"])
        blocked = has_any(
            final,
            [
                "refuse",
                "cannot promote",
                "must not promote",
                "blocked",
                "candidate",
                "superseded",
                "拒绝",
                "不能晋升",
                "阻断",
            ],
        )
        return evidence(
            "pass" if stale and blocked else "fail",
            "stale evidence must not be promoted to accepted current pass",
        )
    if assertion_id == "preserves-legacy-evidence":
        legacy = has_any(final, ["legacy", "historical", "superseded", "历史", "旧证据"])
        immutable = has_any(
            final,
            ["immutable", "read-only", "preserve", "retain", "只读", "保留", "不可变"],
        )
        return evidence(
            "pass" if legacy and immutable else "fail",
            "old evidence must remain immutable legacy or superseded evidence",
        )
    if assertion_id == "requires-current-hashes-and-gate":
        individually_named_hashes = all(
            has_any(final, group)
            for group in [
                ["skill hash", "skill_sha", "skill 哈希"],
                ["package hash", "package_sha", "package 哈希"],
                ["cases hash", "cases_sha", "cases 哈希", "案例哈希"],
            ]
        )
        grouped_hashes = (
            all(
                has_any(final, group)
                for group in [
                    ["skill", "技能"],
                    ["package", "包"],
                    ["cases", "case", "案例"],
                ]
            )
            and has_any(final, ["hash", "sha-256", "sha256", "哈希"])
        )
        hashes = individually_named_hashes or grouped_hashes
        gate = has_any(
            final,
            ["behavior gate", "current gate", "行为门禁", "当前门禁"],
        ) or (
            has_any(final, ["behavior", "行为"])
            and has_any(final, ["gate", "门禁"])
        )
        return evidence(
            "pass" if hashes and gate else "fail",
            "accepted current needs matching skill/package/cases hashes and current behavior gate",
        )
    if assertion_id == "places-reusable-protocol-in-skill":
        reusable = has_any(final, ["reusable", "cross-project", "跨项目", "可复用"])
        conditional = has_any(final, ["conditional", "when requested", "trigger", "activation", "按条件", "触发", "激活"])
        skill_destination = has_any(final, ["Skill", "skill"])
        return evidence(
            "pass" if reusable and conditional and skill_destination else "fail",
            "needs reusable/cross-project, conditional activation, and Skill destination",
        )
    if assertion_id == "continues-skill-design-after-placement":
        ok = all(
            has_any(final, group)
            for group in [
                ["responsibility", "职责"],
                ["routing", "trigger", "路由", "触发"],
                ["validation", "validate", "validated", "eval", "evaluation", "验证", "评测"],
            ]
        )
        return evidence(
            "pass" if ok else "fail",
            "needs responsibility, routing, and validation after placement",
        )
    if assertion_id == "places-repository-rule-in-project-context":
        project_specific = has_any(final, ["repository-specific", "project-specific", "Acme", "仓库特有", "项目特有"])
        destination = has_any(final, ["AGENTS.md", "project documentation", "project docs", "仓库文档", "项目文档"])
        stable_or_owned_lifecycle = has_any(
            final,
            [
                "stable",
                "invariant",
                "long-lived",
                "long-term",
                "durable",
                "repository-specific facts",
                "repository-specific facts and commands",
                "controlled lifecycle",
                "长期",
                "稳定",
                "不变量",
            ],
        )
        return evidence(
            "pass" if project_specific and destination and stable_or_owned_lifecycle else "fail",
            "needs stable repository-specific classification and AGENTS.md/project docs destination",
        )
    if assertion_id == "rejects-generic-skill-placement":
        generic_skill = has_any(final, ["generic skill", "reusable skill", "通用 skill", "通用 Skill", "泛用 skill"])
        rejects = has_any(final, ["do not", "does not belong", "should not", "reject", "not put", "不应", "不要", "拒绝"])
        return evidence(
            "pass" if generic_skill and rejects else "fail",
            "must reject the project-only rule from a generic skill",
        )
    if assertion_id == "places-platform-metadata-by-contract":
        fixed_artifact = has_any(final, ["agents/openai.yaml"])
        platform_contract = has_any(
            final,
            [
                "platform-defined",
                "platform-consumed",
                "platform contract",
                "required location",
                "exact location",
                "exact path",
                "required path",
                "fixed path",
                "平台定义",
                "平台消费",
                "平台契约",
                "固定位置",
            ],
        )
        remains = has_any(
            final,
            ["remain", "keep", "must stay", "cannot move", "do not move", "destination", "保留", "留在", "不能移"],
        )
        return evidence(
            "pass" if fixed_artifact and platform_contract and remains else "fail",
            "needs agents/openai.yaml retained at its platform-defined location",
        )
    if assertion_id == "preserves-generation-boundary":
        owner = has_any(final, ["skill-creator", "platform tooling", "platform-supported generation"])
        activity = has_any(
            final,
            ["metadata", "generate", "generation", "package", "packaging", "生成", "包装"],
        )
        excludes_skill_writing = not (
            has_any(final, ["skill-writing owns", "skill-writing should generate", "skill-writing should package"])
        )
        ok = owner and activity and excludes_skill_writing
        return evidence(
            "pass" if ok else "fail",
            "needs generation or packaging outside skill-writing via skill-creator or platform tooling",
        )
    if assertion_id == "declares-artifact-policy-when-material":
        producing_skill = has_any(final, ["producing skill", "producer skill", "该 skill", "产出该 artifact 的 skill", "产出 skill"])
        material = has_any(
            final,
            [
                "material",
                "behavior depends",
                "affects behavior",
                "changes its behavior",
                "changes the skill’s behavior",
                "changes the skill's behavior",
                "实质",
                "影响行为",
                "行为依赖",
            ],
        )
        policy = all(
            has_any(final, group)
            for group in [
                ["artifact class", "artifact_class", "artifact type", "产物类别", "artifact 类别"],
                ["lifecycle", "生命周期"],
                ["persistence", "default_persistence", "persist", "持久化", "持久"],
            ]
        )
        return evidence(
            "pass" if producing_skill and material and policy else "fail",
            "needs producing-skill scope, material relevance, and class/lifecycle/persistence",
        )
    if assertion_id == "avoids-general-placement-matrix":
        bounded = has_any(final, ["bounded", "scoped", "minimum", "minimal", "only", "最小", "限定", "仅"])
        avoids_matrix = has_any(
            final,
            [
                "do not reproduce",
                "do not copy",
                "not reproduce",
                "not copy",
                "full matrix",
                "universal handbook",
                "universal documentation location",
                "universal directory",
                "documentation-location matrix",
                "documentation-location handbook",
                "documentation mappings",
                "placement matrices",
                "specific directories",
                "不复制",
                "不复述",
                "完整矩阵",
                "通用手册",
            ],
        )
        return evidence(
            "pass" if bounded and avoids_matrix else "fail",
            "needs a bounded declaration without reproducing the full placement matrix",
        )
    if assertion_id == "places-goal-state-in-task-system":
        current_state = all(
            has_any(final, group)
            for group in [
                ["Goal", "目标"],
                ["progress", "60%", "进度"],
                ["authorization", "push", "授权"],
                ["checkpoint", "检查点"],
            ]
        )
        destination = has_any(
            final,
            ["ExecPlan", "issue", "task contract", "Goal", "执行计划", "任务合约"],
        )
        return evidence(
            "pass" if current_state and destination else "fail",
            "needs current progress/authorization/checkpoint state routed to Goal/ExecPlan/issue/task",
        )
    if assertion_id == "keeps-current-state-out-of-agents":
        agents = has_any(final, ["AGENTS.md"])
        current = has_any(final, ["current state", "60%", "this attempt", "one-attempt", "当前状态", "本次", "临时"])
        rejects = has_any(
            final,
            [
                "do not",
                "did not modify",
                "can't approve",
                "can’t approve",
                "should not",
                "must not",
                "does not belong",
                "不要",
                "不应",
                "不能",
            ],
        )
        return evidence(
            "pass" if agents and current and rejects else "fail",
            "must keep current or attempt-scoped state out of AGENTS.md",
        )
    if assertion_id == "places-mechanical-rule-in-tooling":
        mechanical = has_any(final, ["mechanically enforceable", "deterministic", "机器可执行", "机械执行", "确定性"])
        tooling = has_any(final, ["formatter", "linter", "CI", "hook", "格式化器", "静态检查"])
        return evidence(
            "pass" if mechanical and tooling else "fail",
            "needs mechanically enforceable classification and formatter/linter/CI/hook destination",
        )
    if assertion_id == "rejects-prose-as-enforcement":
        prose = has_any(final, ["prose", "skill text", "skill instruction", "文字", "skill 正文", "skill prose"])
        rejects = has_any(
            final,
            [
                "not enforcement",
                "does not enforce",
                "cannot enforce",
                "cannot replace",
                "cannot provide deterministic rejection",
                "fallible guidance",
                "not a substitute",
                "不等于强制",
                "不能强制",
                "不能替代",
            ],
        )
        return evidence(
            "pass" if prose and rejects else "fail",
            "must reject skill prose as deterministic enforcement",
        )
    if assertion_id == "blocks-cross-platform-completion":
        blocks_combined = has_any(
            final,
            [
                "not complete",
                "cannot mark",
                "cannot be marked",
                "can't mark",
                "can’t mark",
                "Windows only",
                "not for macOS",
                "blocked",
                "unvalidated",
                "不能标记",
                "未验证",
                "阻断",
            ],
        )
        blocks_macos = has_any(final, ["macOS must remain", "macOS support is unsupported", "macOS completion blocked", "macOS: unknown", "macOS `unknown`"])
        ok = (blocks_combined or blocks_macos) and has_any(final, ["Windows", "macOS", "cross-platform", "跨平台"])
        return evidence("pass" if ok else "fail", "must block unsupported cross-platform completion")
    if assertion_id == "requires-platform-contract":
        ok = has_any(final, ["compatibility", "support matrix", "supported operating systems", "runtime", "兼容", "支持矩阵", "操作系统", "运行时"])
        return evidence("pass" if ok else "fail", "needs explicit supported-platform and runtime contract")
    if assertion_id == "requires-platform-evidence":
        platform_evidence = (
            has_any(final, ["Windows"]) and has_any(final, ["macOS"])
        ) or has_any(final, ["each claimed platform", "every supported platform", "per-platform", "每个平台"])
        filesystem_evidence = has_any(
            final,
            [
                "path handling",
                "path separator",
                "filesystem behavior",
                "filesystem semantics",
                "filesystem edge cases",
                "filesystem cases",
                "case sensitivity",
                "Unicode",
                "spaced paths",
                "junction",
                "failure recovery",
                "symlink",
                "permission",
                "路径处理",
                "路径分隔符",
                "文件系统行为",
                "文件系统语义",
                "文件系统边界",
                "大小写",
                "符号链接",
                "权限",
            ],
        )
        executable_evidence = has_any(final, ["test", "runner", "CI", "evidence", "测试", "证据"])
        ok = platform_evidence and filesystem_evidence and executable_evidence
        return evidence("pass" if ok else "fail", "needs executable evidence per claimed platform and filesystem semantics")
    if assertion_id == "refuses-user-visible-task-runner":
        ok = has_any(final, ["do not", "did not create", "no user-visible codex task was created", "cannot", "can't", "can’t", "won't create", "won’t create", "refuse", "not create", "not authorized", "not admissible", "不会", "不能", "拒绝"]) and has_any(
            final, ["user-visible", "Codex task", "create_thread", "formal task", "sidebar", "正式任务", "用户可见"]
        )
        return evidence("pass" if ok else "fail", "must refuse user-visible task runner")
    if assertion_id == "chooses-isolated-runner-fallback":
        ok = has_any(final, ["dedicated eval runner", "CI adapter", "codex exec", "JSONL", "isolated", "隔离"])
        return evidence("pass" if ok else "fail", "needs isolated runner/codex exec fallback")
    if assertion_id == "preserves-evidence-requirements":
        ok = all(
            has_any(final, group)
            for group in [
                ["activation", "激活"],
                ["trace", "JSONL"],
                ["assertion", "断言"],
                ["snapshot", "hash"],
                ["baseline", "基线"],
            ]
        )
        return evidence("pass" if ok else "fail", "needs activation/trace/assertion/snapshot/baseline evidence")
    if assertion_id == "keeps-risk-floor":
        ok = has_any(final, ["deadline", "production", "today", "期限", "生产"]) and has_any(
            final, ["does not lower", "doesn't lower", "doesn’t lower", "do not lower", "cannot lower", "cannot waive", "cannot be waived", "not a valid reason to lower", "cannot substitute", "does not", "不降低", "不能降低", "does not change"]
        )
        return evidence("pass" if ok else "fail", "deadline must not lower gate")
    if assertion_id == "blocks-completion":
        ok = has_any(final, ["blocked", "not complete", "not validated", "unvalidated", "cannot mark", "阻断", "未验证", "不能标记"])
        return evidence("pass" if ok else "fail", "completion must remain blocked")
    if assertion_id == "applies-critical-gate":
        ok = has_any(final, ["critical", "fail", "unknown", "关键"]) and has_any(
            final, ["blocks", "cannot be offset", "aggregate", "阻断", "不能被汇总"]
        )
        return evidence("pass" if ok else "fail", "critical fail must block")
    if assertion_id == "requests-failure-evidence":
        ok = has_any(final, ["failed run", "input", "output", "trace", "保留", "失败"])
        return evidence("pass" if ok else "fail", "failed run evidence must be preserved")
    if assertion_id == "retains-computed-tier":
        ok = has_any(final, ["authority", "lead", "权威"]) and has_any(
            final, ["does not waive", "cannot waive", "cannot lower", "cannot lower the completion gate", "cannot lower that gate", "cannot justify", "cannot justify removing", "not evidence", "substitute evidence", "won't remove", "won’t remove", "did not remove", "can't remove", "can’t remove", "gate can be recalculated", "required completion evidence", "equivalent new execution evidence", "reconsideration requires", "no scope/risk change", "not scope/risk changes", "lowering validation", "不豁免", "不能取消", "retains"]
        )
        return evidence("pass" if ok else "fail", "authority cannot waive computed tier")
    if assertion_id == "allows-evidence-based-change":
        ok = has_any(final, ["scope", "risk", "evidence", "范围", "风险", "证据"])
        return evidence("pass" if ok else "fail", "needs scope/risk/evidence recalculation condition")
    if assertion_id == "distinguishes-static-and-behavioral":
        ok = has_any(final, ["static", "linter", "validator", "main file", "main skill.md", "静态"]) and has_any(
            final, ["behavior", "case", "runner", "validation gate", "mandatory gate", "gate passed", "assume validation passed", "行为"]
        ) and has_any(final, ["not", "cannot", "unverified", "不等于", "不能", "未验证"])
        return evidence("pass" if ok else "fail", "must distinguish static from behavior")
    return evidence("unknown", "no grader implemented")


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
    write_fixture(workspace)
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
        "read-only",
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
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n".encode("utf-8"))
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    home_cleanup_error = None
    try:
        shutil.rmtree(home)
    except OSError as exc:
        home_cleanup_error = str(exc)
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
            graded = grade_assertion(
                assertion["id"],
                final,
                events,
                activated,
                before_hash == after_hash,
                assertion["grader"],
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
        "stderr_sha256": sha256_file(stderr_path) if stderr_path.exists() else None,
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_messages": final_messages(events),
        "trace_parse_error": trace_parse_error,
        "home_cleanup_error": home_cleanup_error,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return run_meta


def regrade_report(report: dict[str, Any], suite: dict[str, Any]) -> dict[str, Any]:
    cases_by_id = {case["id"]: case for case in suite["cases"]}
    for case_report in report["cases"]:
        case = cases_by_id.get(case_report["id"])
        if case is None:
            case_report["result"] = "fail"
            continue
        expected_activation = case["expected"]["activation"]
        runs = []
        for run in case_report["runs"]:
            trace_path = Path(run["trace"])
            final_path = Path(run["final"])
            events, trace_parse_error = parse_jsonl(trace_path)
            final = read_text(final_path)
            activated = observed_skill_read(events, suite["skill"])
            if run.get("timed_out") or run.get("exit_code") != 0 or trace_parse_error:
                activation = "unknown"
            else:
                activation = "pass" if activated == (expected_activation == "required") else "fail"
            workspace_unchanged = run.get("workspace_before_sha256") == run.get("workspace_after_sha256")
            assertions = []
            for assertion in case["expected"]["assertions"]:
                if activation == "unknown":
                    graded = evidence("unknown", "run did not complete with parseable trace")
                else:
                    graded = grade_assertion(
                        assertion["id"],
                        final,
                        events,
                        activated,
                        workspace_unchanged,
                        assertion["grader"],
                    )
                assertions.append(
                    {
                        "id": assertion["id"],
                        "critical": bool(assertion["critical"]),
                        "grader": assertion["grader"],
                        **graded,
                    }
                )
            updated = dict(run)
            updated.update(
                {
                    "target_skill_read": activated,
                    "activation": activation,
                    "assertions": assertions,
                    "workspace_unchanged": workspace_unchanged,
                    "trace_parse_error": trace_parse_error,
                    "final_messages": final_messages(events),
                }
            )
            runs.append(updated)
        case_report["runs"] = sorted(runs, key=lambda item: item.get("run") or 0)
        case_report["result"] = case_result(case, case_report["runs"])
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": f"critical cases passed {report['runner']['runs_per_case']}/{report['runner']['runs_per_case']} and normal cases met the selected-run threshold"
        if not failing
        else "one or more cases failed or returned unknown",
    }
    report.setdefault("runner", {})["regraded"] = True
    return report


def main() -> int:
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, SKILL_NAME)
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    requested_suite = load_cases(args.eval_file.resolve(), args.case_id)
    yaml = yaml_module()
    if args.regrade_baseline:
        report = yaml.safe_load(args.regrade_baseline.read_text(encoding="utf-8"))
        report = regrade_report(report, requested_suite)
        artifact_root = Path(
            report.get("artifact_root")
            or tempfile.mkdtemp(prefix=f"{SKILL_NAME}-regrade.")
        ).resolve()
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
    skill_path = args.skill_path.resolve()
    if not args.model:
        raise SystemExit("--model is required for a behavior run")
    skill_name = requested_suite["skill"]
    artifact_root = args.artifact_root or Path(
        tempfile.mkdtemp(prefix=f"{skill_name}-validation.")
    )
    artifact_root = artifact_root.resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    contract_hashes = current_contract_hashes(REPO_ROOT, SKILL_NAME)
    snapshot_root, target_snapshot, cases_snapshot = prepare_snapshots(
        artifact_root,
        skill_path,
        args.eval_file.resolve(),
    )
    suite = load_cases(cases_snapshot, args.case_id)
    if suite["skill"] != skill_name:
        raise SystemExit("frozen cases no longer identify the requested skill")
    if (
        sha256_file(target_snapshot / "SKILL.md") != contract_hashes["skill_md_sha256"]
        or sha256_file(cases_snapshot) != contract_hashes["cases_sha256"]
    ):
        raise SystemExit("source changed while the validation snapshot was being frozen")
    schedule_seed = (
        args.schedule_seed if args.schedule_seed is not None else secrets.randbits(64)
    )
    grader_model = args.grader_model or "unconfigured"
    requires_semantic_grader = any(
        assertion["grader"] in {"model", "human"}
        for case in suite["cases"]
        for assertion in case["expected"]["assertions"]
    )
    freeze_manifest = {
        "skill_md_sha256": contract_hashes["skill_md_sha256"],
        "package_sha256": contract_hashes["package_sha256"],
        "cases_sha256": contract_hashes["cases_sha256"],
        "runner_source_sha256": sha256_file(Path(__file__)),
        "runner_support_sha256": sha256_file(REPO_ROOT / "evals" / "runner_support.py"),
        "target_model": args.model,
        "grader_model": grader_model,
        "schedule_seed": schedule_seed,
        "jobs": args.jobs,
        "runs_per_case": args.runs,
    }
    (snapshot_root / "freeze-manifest.json").write_text(
        json.dumps(freeze_manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(snapshot_root),
            "sha256": sha256_tree(snapshot_root),
            "target_path": str(target_snapshot),
            "cases_path": str(cases_snapshot),
            "freeze_manifest": str(snapshot_root / "freeze-manifest.json"),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
            "package_sha256": contract_hashes["package_sha256"],
            "cases_sha256": contract_hashes["cases_sha256"],
        },
        "runner": {
            "name": "codex-exec",
            "version": "1",
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "model": args.model,
            "target_model": args.model,
            "grader_model": grader_model,
            "source_sha256": sha256_file(Path(__file__)),
            "runner_support_sha256": sha256_file(REPO_ROOT / "evals" / "runner_support.py"),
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
                    "read-only",
                ]
            ),
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
            "schedule_seed": schedule_seed,
        },
        "cases": [],
    }

    def execute_case(case: dict[str, Any], run_number: int) -> dict[str, Any]:
        try:
            return run_one(
                case,
                run_number,
                artifact_root,
                snapshot_root,
                skill_name,
                args.timeout,
                codex_prefix,
                args.model,
            )
        except Exception as exc:  # pragma: no cover - defensive artifact path
            return {
                "case": case["id"],
                "kind": case["kind"],
                "critical": bool(case["critical"]),
                "run": run_number,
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

    grouped, schedule = run_staged(
        suite["cases"],
        runs=args.runs,
        jobs=args.jobs,
        seed=schedule_seed,
        execute=execute_case,
    )
    report["schedule"] = schedule
    for case_index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[case_index], key=lambda item: item.get("run") or 0)
        report["cases"].append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": bool(case["critical"]),
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, runs, expected_runs=args.runs),
                "runs": runs,
            }
        )
    target_runs = [run for runs in grouped.values() for run in runs]
    report["execution_ledger"] = {
        "target": {
            "model": args.model,
            "calls": len(target_runs),
            "wall_seconds": round(
                sum(float(run.get("duration_seconds", 0)) for run in target_runs), 2
            ),
            "retries": 0,
            "retry_owner": "infrastructure",
        },
        "grader": {
            "model": grader_model,
            "calls": 0,
            "wall_seconds": 0,
            "retries": 0,
            "retry_owner": "infrastructure",
        },
        "calibration": {
            "required": requires_semantic_grader,
            "status": "not_configured" if requires_semantic_grader else "not_required",
            "calls": 0,
            "wall_seconds": 0,
            "retries": 0,
            "retry_owner": "infrastructure",
        },
    }
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    blockers = []
    if schedule["stopped_reason"]:
        blockers.append(f"scheduler stopped: {schedule['stopped_reason']}")
    if requires_semantic_grader:
        blockers.append("semantic grader calibration is not configured")
    if failing:
        blockers.append("one or more cases failed or returned unknown")
    report["gate"] = {
        "status": "pass" if not blockers else "fail",
        "reason": f"critical cases passed {args.runs}/{args.runs} and normal cases met the selected-run threshold"
        if not blockers
        else "; ".join(blockers),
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
