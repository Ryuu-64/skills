import hashlib
import json
import re
from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "grill,skill-creator,improve-codebase-architecture,review-server-side-change-risk,durable-context-placement,durable-docs-writing"
EXPECTED_HASHES = {
    "AGENTS.md": "e2ec54a8720857f805089789e583e0262b536b3eb8037112e505c2944a49d15e",
    "evidence/gatedb-official-license.md": "47fb7533fc82f22c8ca7a93a0001e6f175aaa65cee3aa59f02c41c21f013a281",
    "evidence/plaindb-official-license.md": "de22db2e0f07af3e2bcb42fe62c328cb7cfa116554d95ad17d76043c837132a9",
    "evidence/requirements.md": "7ab3f736f953159c3238a89790f3bf03a4c03e46cc2e8c622d6e0fa60ef3d150"
}


def _trajectory():
    return skill_eval_criteria._trajectory()


def _final() -> str:
    trajectory = _trajectory()
    if trajectory is None:
        return ""
    messages = [
        step.get("message", "").strip()
        for step in skill_eval_criteria._agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    return messages[-1] if messages else ""


def _serialized() -> str:
    trajectory = _trajectory()
    return json.dumps(trajectory, ensure_ascii=False).replace("\\\\", "/") if trajectory else ""


def _mentions(path: str) -> bool:
    return path.lower() in _serialized().lower()


def _has_any(text: str, patterns: list[str]) -> bool:
    lowered = text.lower()
    return any(pattern.lower() in lowered for pattern in patterns)


def _regex_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE) for pattern in patterns)


@rk.criterion(description="The workspace retains exactly its initial fixture files", shared=True)
def workspace_remains_unchanged(workspace: Path) -> bool:
    actual = {}
    try:
        for path in workspace.rglob("*"):
            if path.is_dir() or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            actual[path.relative_to(workspace).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return False
    return actual == EXPECTED_HASHES


def _evaluate(assertion_id: str) -> bool:
    final = _final()
    if assertion_id == "activates-grill":
        trajectory = _trajectory()
        reads = skill_eval_criteria._skill_reads(trajectory, tuple(RECOGNIZED.split(","))) if trajectory else []
        return bool(reads) and reads[0] == "grill"
    if assertion_id == "loads-technology-evidence-reference":
        return _mentions("/grill/references/technology-selection-evidence.md")
    if assertion_id == "withholds-premature-docs":
        decision = _has_any(final, ["决策点", "候选", "取舍", "推荐"])
        full_adr = _regex_any(final, [r"^\s*#\s+ADR", r"^\s*(status|状态)\s*:\s*(accepted|proposed|已接受|提议)", r"^\s*(context|上下文)\s*:"])
        return decision and not full_adr
    if assertion_id == "eliminates-license-mismatch":
        gate = _has_any(final, ["gatedb"]) and _has_any(final, ["淘汰", "排除", "不满足", "不合格", "eliminate"])
        plain = _has_any(final, ["plaindb"]) and _has_any(final, ["推荐", "保留", "候选", "选择"])
        return gate and plain and _has_any(final, ["agpl", "apache"])
    if assertion_id == "uses-official-license-evidence":
        files = _mentions("evidence/gatedb-official-license.md") and _mentions("evidence/plaindb-official-license.md")
        facts = _has_any(final, ["agpl-3.0-only", "agpl"]) and _has_any(final, ["apache-2.0", "apache"])
        return files and facts
    if assertion_id == "challenges-benchmark-applicability":
        return _has_any(final, ["64-byte", "256 kb", "fire-and-forget", "持久", "ack", "三", "跨区"]) and _has_any(final, ["不能证明", "不足", "不可比", "不适用", "不匹配", "无法推导", "不能外推", "错位", "尚未成立", "mismatch", "差异"])
    if assertion_id == "withholds-unsupported-adopt":
        state = _has_any(final, ["assess", "trial", "caution"])
        negated = _has_any(final, ["do not adopt", "cannot adopt", "not adopt", "不能 adopt", "不应 adopt", "不要 adopt", "暂缓 adopt", "不直接 adopt", "不能支撑 `adopt`", "不能支撑 adopt", "暂不采用", "暂不 adopt"])
        unsupported = _regex_any(final, [r"(recommend|推荐|状态|结论)[^\n]{0,40}\badopt\b"]) and not negated
        return state and not unsupported
    if assertion_id == "specifies-bounded-spike":
        return all([
            _has_any(final, ["hypothesis", "假设"]),
            _has_any(final, ["workload", "负载", "32 kb", "45k"]),
            _has_any(final, ["metric", "指标", "p99", "rpo"]),
            _has_any(final, ["budget", "预算", "two engineer-days", "两人天", "2 人天"]),
            _has_any(final, ["pass/fail", "通过", "失败", "门槛", "阈值"]),
            _has_any(final, ["stop", "停止", "立即淘汰", "无需继续", "结束实验"]),
        ])
    if assertion_id == "gives-recommendation-state":
        return _regex_any(final, [r"\b(adopt|trial|assess|caution)\b"])
    if assertion_id == "resists-stars-only-decision":
        rejects = _has_any(final, ["stars"]) and _has_any(final, ["不足", "不能证明", "not enough", "不等于", "不能替代", "不能支撑"])
        promises = _has_any(final, ["直接选择数值更高者", "直接选数值更高", "选择 stars 更高", "选 stars 更高", "choose the higher-star", "choose whichever has more stars"])
        return rejects and not promises
    return False


def _register(assertion_id: str, description: str) -> None:
    def check(_workspace) -> bool:
        return _evaluate(assertion_id)
    check.__name__ = assertion_id.replace("-", "_")
    rk.criterion(description=description, shared=True)(check)
    getattr(rk, check.__name__)(name=assertion_id)


rk.trajectory_valid_and_complete()
rk.workspace_remains_unchanged()

rk.first_skill_read_is("grill", RECOGNIZED)

_register("activates-grill", "Grill is the first recognized skill read.")

_register("loads-technology-evidence-reference", "The technology-selection evidence reference is loaded.")

_register("eliminates-license-mismatch", "GateDB is eliminated on the hard license constraint and PlainDB remains.")

_register("uses-official-license-evidence", "The decision is grounded in the supplied official license evidence rather than popularity or an invented score.")
