"""Repository-policy loading and validation."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from .common import issue, load_yaml, safe_relative_path


POLICY_KEYS = {
    "schema_version",
    "required_metadata_keys",
    "allowed_root_entries",
    "require_compatibility_for_scripts",
    "skill_rules",
}
POLICY_RULE_KEYS = {"required_files", "required_direct_references"}


def string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise ValueError(f"{field} must be a list of non-empty strings")
    if len(set(value)) != len(value):
        raise ValueError(f"{field} must not contain duplicates")
    return value


def load_policy(path: Path, yaml: Any) -> dict[str, Any]:
    policy = load_yaml(path, yaml, "policy")
    if not isinstance(policy, dict):
        raise ValueError("Policy must be a mapping")
    unknown = sorted(set(policy) - POLICY_KEYS)
    if unknown:
        raise ValueError(f"Unknown policy keys: {', '.join(unknown)}")
    if type(policy.get("schema_version")) is not int or policy["schema_version"] != 1:
        raise ValueError("policy schema_version must be integer 1")
    if type(policy.get("require_compatibility_for_scripts", False)) is not bool:
        raise ValueError("require_compatibility_for_scripts must be boolean")

    for field in ("required_metadata_keys", "allowed_root_entries"):
        values = string_list(policy.get(field, []), field)
        for value in values:
            safe_relative_path(value, field, root_only=field == "allowed_root_entries")

    rules = policy.get("skill_rules", {})
    if not isinstance(rules, dict):
        raise ValueError("skill_rules must be a mapping")
    for skill_name, rule in rules.items():
        if not isinstance(skill_name, str) or not isinstance(rule, dict):
            raise ValueError("skill_rules must map names to mappings")
        unknown = sorted(set(rule) - POLICY_RULE_KEYS)
        if unknown:
            raise ValueError(f"Unknown keys for skill_rules.{skill_name}: {', '.join(unknown)}")
        for field in POLICY_RULE_KEYS:
            for value in string_list(rule.get(field, []), f"skill_rules.{skill_name}.{field}"):
                safe_relative_path(value, f"skill_rules.{skill_name}.{field}")
    return policy


def add_findings(
    root: Path,
    skill_text: str,
    frontmatter: dict[str, Any],
    policy: dict[str, Any],
    errors: list[dict[str, str]],
    direct_references: Callable[[Path, str], set[str]],
) -> None:
    metadata = frontmatter.get("metadata")
    for key in policy.get("required_metadata_keys", []):
        if not isinstance(metadata, dict) or key not in metadata:
            issue(errors, "policy.metadata_required", f"repository policy requires metadata.{key}")

    scripts = root / "scripts"
    has_bundled_script = scripts.is_dir() and any(path.is_file() for path in scripts.rglob("*"))
    if (
        policy.get("require_compatibility_for_scripts", False)
        and has_bundled_script
        and not frontmatter.get("compatibility")
    ):
        issue(
            errors,
            "policy.compatibility_required",
            "repository policy requires compatibility when bundled scripts are present",
        )

    allowed = set(policy.get("allowed_root_entries", []))
    if allowed:
        for entry in sorted(root.iterdir()):
            if entry.name not in allowed:
                issue(errors, "policy.root_entry", f"root entry is not allowed: {entry.name}")

    rule = policy.get("skill_rules", {}).get(root.resolve().name, {})
    for path in rule.get("required_files", []):
        if not (root / path).exists():
            issue(errors, "policy.file_required", f"repository policy requires file: {path}")
    direct = direct_references(root.resolve(), skill_text)
    for path in rule.get("required_direct_references", []):
        if path not in direct:
            issue(
                errors,
                "policy.reference_required",
                f"SKILL.md must directly reference: {path}",
            )
