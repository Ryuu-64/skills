"""Derive repository validation requirements and conclusions."""

from __future__ import annotations

VALIDATION_LEVELS = {
    "deterministic-checked": 1,
    "targeted-validated": 2,
    "regression-checked": 3,
    "full-validated": 4,
}
SCOPE_LEVELS = {
    "deterministic": ("deterministic-checked", "deterministic-checked"),
    "targeted": ("targeted-validated", "targeted-validated"),
    "regression": ("regression-checked", "regression-checked"),
    "full": ("full-validated", "full-validated"),
}
CONCLUSION_LABELS = {
    "deterministic-checked": "基础检查通过",
    "targeted-validated": "指定范围验证通过",
    "regression-checked": "变更回归验证通过",
    "full-validated": "全量正式验收通过",
    "blocked": "阻断（尚未达到所需验收）",
    "none": "不构成验收结论",
}


def validation_metadata(
    scope: str,
    *,
    passed: bool,
    required_level: str | None = None,
    finalizable: bool = True,
) -> dict[str, str | bool]:
    """Keep scope, achieved evidence and repository-policy floor distinct."""

    if scope not in SCOPE_LEVELS:
        return {
            "level": "none",
            "attained_level": "none",
            "conclusion": "none",
            "label": CONCLUSION_LABELS["none"],
            "passed": False,
        }
    attained, conclusion = SCOPE_LEVELS[scope]
    required = required_level or attained
    if required not in VALIDATION_LEVELS:
        raise ValueError(f"unknown validation level: {required}")
    effective = max((attained, required), key=lambda level: VALIDATION_LEVELS[level])
    is_conclusive = (
        passed
        and finalizable
        and VALIDATION_LEVELS[attained] >= VALIDATION_LEVELS[required]
    )
    resolved_conclusion = conclusion if is_conclusive else "blocked"
    return {
        "level": effective,
        "attained_level": attained,
        "conclusion": resolved_conclusion,
        "label": CONCLUSION_LABELS[resolved_conclusion],
        "passed": is_conclusive,
    }
