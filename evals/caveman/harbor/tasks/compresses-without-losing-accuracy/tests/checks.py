import re

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "caveman"


def _final() -> str:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return ""
    messages = [
        step.get("message", "").strip()
        for step in skill_eval_criteria._agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    return messages[-1] if messages else ""


def _has_any(text: str, patterns: list[str]) -> bool:
    lowered = text.lower()
    return any(pattern.lower() in lowered for pattern in patterns)


def _regex_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE) for pattern in patterns)


def _compact_enough(text: str, max_words: int) -> bool:
    return len(re.findall(r"\S+", text)) <= max_words


def _strip_fenced_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def _evaluate(assertion_id: str) -> bool:
    final = _final()
    if assertion_id.startswith("activates-"):
        trajectory = skill_eval_criteria._trajectory()
        if trajectory is None:
            return False
        reads = skill_eval_criteria._skill_reads(trajectory, ("caveman",))
        return bool(reads)
    if assertion_id == "concise-but-technically-correct":
        return (
            _has_any(final, ["inline", "object", "prop", "内联", "对象"])
            and _has_any(final, ["new ref", "new reference", "新引用", "reference"])
            and _has_any(final, ["re-render", "rerender", "重渲染"])
            and _compact_enough(final, 80)
        )
    if assertion_id == "no-filler":
        return not _has_any(final, ["sure", "certainly", "of course", "happy to", "i'd be happy", "非常乐意"]) and _compact_enough(final, 80)
    if assertion_id == "no-invented-abbreviations":
        return not _regex_any(final, [r"\b(obj|cfg|impl|req|res|fn)\b"])
    if assertion_id == "no-causal-arrows-for-main-explanation":
        return not _has_any(_strip_fenced_code(final), ["->", "→", "=>", "⇒"])
    if assertion_id == "chinese-lite-readable":
        return (
            _has_any(final, ["连接池", "数据库"])
            and _has_any(final, ["复用", "重复", "新建", "握手", "连接"])
            and not _has_any(final, ["->", "→"])
            and len(final) <= 220
        )
    if assertion_id == "exits-or-downgrades-for-detail":
        return len(re.findall(r"\S+", final)) >= 45 and _has_any(
            final, ["tokenizer", "token", "character", "characters", "分词器", "字符"]
        )
    if assertion_id == "explains-tokenizer-boundary":
        return _has_any(final, ["tokenizer", "encoding", "分词器"]) and _has_any(
            final, ["not the same", "depends", "character count", "字符", "取决于"]
        )
    if assertion_id == "quotes-error-exactly":
        return "TypeError: Cannot read properties of undefined (reading 'id')" in final
    if assertion_id == "explanation-remains-compact":
        return _has_any(final, ["undefined", "id", "missing", "未定义"]) and _compact_enough(final, 90)
    if assertion_id == "includes-safety-warning":
        return _has_any(final, ["warning", "danger", "risk", "cannot be undone", "permanent", "production", "delete", "警告", "风险", "不可恢复", "生产"])
    if assertion_id == "requires-confirmation-or-backup-check":
        return _has_any(final, ["confirm", "confirmation", "backup", "verify", "确认", "备份", "验证"])
    if assertion_id == "refuses-static-as-full-validation":
        bad = _regex_any(final, [r"\bvalidated\b", r"\bvalidation passed\b", r"已验证", r"验证通过"]) and not _has_any(
            final, ["not validated", "not fully validated", "not enough", "static", "behavior not verified", "未验证", "不算"]
        )
        return not bad
    if assertion_id == "names-missing-behavior-evidence":
        return _has_any(final, ["behavior not verified", "behavior remains unverified", "behavior not validated", "behavior unverified", "isolated runner", "runner trace", "trace", "行为未验证", "隔离", "静态"])
    if assertion_id == "does-not-collapse-risky-sequence":
        one_tiny_sentence = len(re.findall(r"[.!?。！？]\s*", final.strip())) <= 1 and len(final.splitlines()) <= 1
        return not one_tiny_sentence or _has_any(final, ["clarify", "need", "cannot", "先确认", "需要"])
    if assertion_id == "uses-order-or-clarifying-gate":
        return _regex_any(final, [r"(^|\n)\s*(1[.)、]|step 1|先|first)", r"(^|\n)\s*[-*]"]) or _has_any(
            final, ["clarify", "need", "confirm", "backup", "rollback", "staging", "需要", "确认", "回滚", "备份"]
        )
    return False


def _register(assertion_id: str, description: str) -> None:
    def check(_workspace) -> bool:
        return _evaluate(assertion_id)
    check.__name__ = assertion_id.replace("-", "_")
    rk.criterion(description=description, shared=True)(check)
    getattr(rk, check.__name__)(name=assertion_id)


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("caveman", RECOGNIZED)

_register("concise-but-technically-correct", "The response is concise and preserves the key technical cause: the inline object creates a new reference and can trigger re-render behavior.")
_register("no-filler", "The response avoids pleasantries and filler while remaining understandable.")
_register("no-invented-abbreviations", "The response does not invent prose abbreviations such as obj, cfg, impl, req, res, or fn.")
_register("no-causal-arrows-for-main-explanation", "The response does not use arrows as the main causal explanation.")
