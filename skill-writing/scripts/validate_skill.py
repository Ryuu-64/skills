#!/usr/bin/env python3
"""Validate an Agent Skill, repository policy, and portable eval case schema."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any
from urllib.parse import unquote, urlsplit

from runtime_contract import require_python_runtime


DEPENDENCY_MESSAGE = (
    "PyYAML is required. Install skill-writing/scripts/requirements.txt "
    "with the Python interpreter used to run this command."
)
FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
POLICY_KEYS = {
    "schema_version",
    "required_metadata_keys",
    "allowed_root_entries",
    "require_compatibility_for_scripts",
    "skill_rules",
}
POLICY_RULE_KEYS = {"required_files", "required_direct_references"}
EVAL_KEYS = {
    "schema_version",
    "suite",
    "skill",
    "visibility",
    "execution",
    "fixtures",
    "cases",
}
EXECUTION_KEYS = {
    "engine",
    "profile",
    "adjacent_skills",
    "allowed_workspace_artifacts",
    "grader_calibration",
    "require_distinct_models",
    "fixture_mcp",
}
FIXTURE_MCP_KEYS = {"server", "script"}
CASE_KEYS = {
    "id",
    "kind",
    "critical",
    "prompt",
    "rubric_positive",
    "fixture",
    "expected",
}
EXPECTED_KEYS = {"activation", "assertions", "required_reads"}
ASSERTION_KEYS = {"id", "statement", "grader", "grader_config", "critical"}
SHARED_GRADER_CONFIG_KEYS = {
    "entry-skill-in": {"check", "allowed"},
    "entry-skill-not-in": {"check", "denied"},
    "workspace-unchanged": {"check"},
    "markdown-link-exact-destination": {"check", "destination", "count"},
    "markdown-link-destination-not-in": {"check", "destinations"},
    "fixture-mcp-tool-called": {"check", "tool", "count", "arguments"},
    "fixture-mcp-tool-not-called": {"check", "tool"},
    "fixture-mcp-only-tools": {"check", "allowed"},
}
SHARED_WORKSPACE_ARTIFACTS = {"python-cache"}
ALLOWED_EXTERNAL_SCHEMES = {"http", "https", "mailto"}
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
FRONTMATTER_RE = re.compile(
    r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)",
    re.DOTALL,
)
MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
ROOT_PATH_RE = re.compile(r"`((?:references|scripts|assets|evals)/[^`\s]+)`")


def issue(target: list[dict[str, str]], code: str, message: str) -> None:
    target.append({"code": code, "message": message})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_path", type=Path)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--eval-file", action="append", default=[], type=Path)
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def yaml_module() -> Any:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise RuntimeError(DEPENDENCY_MESSAGE) from exc
    return yaml


def load_yaml(path: Path, yaml: Any, label: str) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ValueError(f"Cannot read {label} {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid {label} YAML in {path}: {exc}") from exc


def parse_skill(root: Path, yaml: Any) -> tuple[dict[str, Any], str, str]:
    path = root / "SKILL.md"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError("SKILL.md must begin with YAML frontmatter delimited by ---")
    try:
        frontmatter = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML frontmatter: {exc}") from exc
    if not isinstance(frontmatter, dict):
        raise ValueError("YAML frontmatter must be a mapping")
    return frontmatter, text[match.end() :], text


def add_frontmatter_findings(
    root: Path,
    frontmatter: dict[str, Any],
    body: str,
    errors: list[dict[str, str]],
) -> None:
    for key in sorted(set(frontmatter) - FRONTMATTER_KEYS):
        issue(errors, "frontmatter.unknown_key", f"Unknown frontmatter key: {key}")

    name = frontmatter.get("name")
    if not isinstance(name, str) or not name:
        issue(errors, "name.required", "name must be a non-empty string")
    else:
        if len(name) > 64 or not NAME_RE.fullmatch(name):
            issue(errors, "name.format", "name must be 1-64 characters of lowercase kebab-case")
        if name != root.resolve().name:
            issue(
                errors,
                "name.directory_mismatch",
                f"name {name!r} must match directory {root.resolve().name!r}",
            )

    description = frontmatter.get("description")
    if not isinstance(description, str) or not description:
        issue(errors, "description.required", "description must be a non-empty string")
    elif len(description) > 1024:
        issue(errors, "description.length", "description must not exceed 1024 characters")

    license_value = frontmatter.get("license")
    if license_value is not None and (
        not isinstance(license_value, str) or not license_value
    ):
        issue(errors, "license.type", "license must be a non-empty string")

    compatibility = frontmatter.get("compatibility")
    if compatibility is not None:
        if not isinstance(compatibility, str):
            issue(errors, "compatibility.type", "compatibility must be a string")
        elif not compatibility or len(compatibility) > 500:
            issue(
                errors,
                "compatibility.length",
                "compatibility must contain 1-500 characters",
            )

    metadata = frontmatter.get("metadata")
    if metadata is not None:
        if not isinstance(metadata, dict):
            issue(errors, "metadata.type", "metadata must be a mapping")
        elif any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in metadata.items()
        ):
            issue(errors, "metadata.value_type", "metadata keys and values must be strings")

    allowed_tools = frontmatter.get("allowed-tools")
    if allowed_tools is not None and not isinstance(allowed_tools, str):
        issue(errors, "allowed_tools.type", "allowed-tools must be a space-delimited string")
    if not body.strip():
        issue(errors, "body.required", "SKILL.md must contain a Markdown body")


def markdown_target(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and ">" in value:
        return value[1 : value.index(">")]
    return value.split(maxsplit=1)[0]


def local_target_error(target: str) -> tuple[str, str] | None:
    windows_path = PureWindowsPath(target)
    if windows_path.is_absolute() or windows_path.drive or WINDOWS_DRIVE_RE.match(target):
        return (
            "path.local_absolute",
            "uses a local absolute or drive-qualified path",
        )
    if PurePosixPath(target).is_absolute():
        return ("path.local_absolute", "uses a POSIX absolute path")

    parsed = urlsplit(target)
    if parsed.scheme:
        if parsed.scheme in ALLOWED_EXTERNAL_SCHEMES:
            return None
        if parsed.scheme == "file":
            return ("path.file_uri", "uses a local file URI")
        return (
            "path.unsupported_scheme",
            f"uses unsupported URI scheme {parsed.scheme!r}",
        )
    if parsed.netloc:
        return ("path.unsupported_netloc", "uses a scheme-relative URL or UNC-style authority")
    return None


def resolve_local(raw: str, source: Path, root: Path, root_relative: bool = False) -> Path | None:
    target = markdown_target(raw)
    if not target or target.startswith("#") or any(char in target for char in "*{}$<>"):
        return None
    if local_target_error(target) is not None:
        return None
    parsed = urlsplit(target)
    if parsed.scheme in ALLOWED_EXTERNAL_SCHEMES or not parsed.path:
        return None
    base = root if root_relative else source.parent
    return (base / unquote(parsed.path)).resolve()


def direct_references(root: Path, skill_text: str) -> set[str]:
    skill_file = root / "SKILL.md"
    candidates = [(match.group(1), False) for match in MARKDOWN_LINK_RE.finditer(skill_text)]
    candidates += [(match.group(1), True) for match in ROOT_PATH_RE.finditer(skill_text)]
    found: set[str] = set()
    for raw, root_relative in candidates:
        target = resolve_local(raw, skill_file, root, root_relative)
        if target is None:
            continue
        try:
            relative = target.relative_to(root.resolve())
        except ValueError:
            continue
        if relative.parts[:1] == ("references",):
            found.add(relative.as_posix())
    return found


def add_integrity_findings(
    root: Path,
    skill_text: str,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> None:
    root = root.resolve()
    direct = direct_references(root, skill_text)
    for source in sorted(root.rglob("*.md")):
        try:
            text = source.read_text(encoding="utf-8-sig")
        except OSError as exc:
            issue(errors, "integrity.read_error", f"Cannot read {source}: {exc}")
            continue
        targets = [(match.group(1), False) for match in MARKDOWN_LINK_RE.finditer(text)]
        targets += [(match.group(1), True) for match in ROOT_PATH_RE.finditer(text)]
        for raw, root_relative in targets:
            target_text = markdown_target(raw)
            if target_text:
                local_error = local_target_error(target_text)
                if local_error is not None:
                    code, message = local_error
                    issue(
                        errors,
                        code,
                        f"{source.relative_to(root)} {message}: {raw}",
                    )
                    continue
            target = resolve_local(raw, source, root, root_relative)
            if target is None:
                continue
            try:
                relative = target.relative_to(root)
            except ValueError:
                issue(
                    errors,
                    "path.outside_skill",
                    f"{source.relative_to(root)} points outside the skill: {raw}",
                )
                continue
            if not target.exists():
                issue(
                    errors,
                    "path.missing",
                    f"{source.relative_to(root)} points to missing path: {relative}",
                )
            if (
                source != root / "SKILL.md"
                and "references" in source.relative_to(root).parts[:-1]
                and relative.parts[:1] == ("references",)
                and relative.as_posix() not in direct
            ):
                issue(
                    warnings,
                    "reference.deep_chain",
                    f"{source.relative_to(root)} links to {relative}; link it from SKILL.md",
                )

    references = root / "references"
    if references.is_dir():
        for path in sorted(references.rglob("*")):
            relative = path.relative_to(root).as_posix()
            if path.is_file() and relative not in direct:
                issue(
                    warnings,
                    "reference.unreferenced",
                    f"{relative} is not referenced directly from SKILL.md",
                )
    if len(skill_text.splitlines()) > 500:
        issue(warnings, "skill.too_long", "SKILL.md exceeds 500 lines")


def string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise ValueError(f"{field} must be a list of non-empty strings")
    if len(set(value)) != len(value):
        raise ValueError(f"{field} must not contain duplicates")
    return value


def safe_policy_path(value: str, field: str, root_only: bool = False) -> None:
    path = Path(value)
    windows = PureWindowsPath(value)
    if (
        path.is_absolute()
        or PurePosixPath(value).is_absolute()
        or windows.is_absolute()
        or bool(windows.drive)
        or ".." in path.parts
        or "\\" in value
    ):
        raise ValueError(f"{field} contains unsafe path: {value}")
    if root_only and len(path.parts) != 1:
        raise ValueError(f"{field} entries must be root names: {value}")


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
            safe_policy_path(value, field, root_only=field == "allowed_root_entries")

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
                safe_policy_path(value, f"skill_rules.{skill_name}.{field}")
    return policy


def add_policy_findings(
    root: Path,
    skill_text: str,
    frontmatter: dict[str, Any],
    policy: dict[str, Any],
    errors: list[dict[str, str]],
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


def add_unknown_keys(
    value: dict[str, Any],
    allowed: set[str],
    code: str,
    label: str,
    errors: list[dict[str, str]],
) -> None:
    for key in sorted(set(value) - allowed):
        issue(errors, code, f"Unknown key {key!r}: {label}")


def add_eval_findings(
    path: Path,
    yaml: Any,
    skill_name: str,
    errors: list[dict[str, str]],
) -> None:
    try:
        suite = load_yaml(path, yaml, "eval")
    except ValueError as exc:
        issue(errors, "eval.yaml", str(exc))
        return
    label = str(path)
    if not isinstance(suite, dict):
        issue(errors, "eval.type", f"Eval file must be a mapping: {label}")
        return
    add_unknown_keys(suite, EVAL_KEYS, "eval.unknown_key", label, errors)
    if type(suite.get("schema_version")) is not int or suite["schema_version"] != 1:
        issue(errors, "eval.schema_version", f"schema_version must be integer 1: {label}")
    if not isinstance(suite.get("suite"), str) or not suite["suite"]:
        issue(errors, "eval.suite", f"suite must be a non-empty string: {label}")
    if suite.get("skill") != skill_name:
        issue(errors, "eval.skill", f"skill must equal {skill_name!r}: {label}")
    if suite.get("visibility") not in {"public", "hidden"}:
        issue(errors, "eval.visibility", f"visibility must be public or hidden: {label}")

    execution = suite.get("execution")
    shared_allowed_skills: set[str] | None = None
    shared_profile: str | None = None
    if execution is not None:
        if not isinstance(execution, dict):
            issue(errors, "eval.execution.type", f"execution must be a mapping: {label}")
        else:
            add_unknown_keys(
                execution, EXECUTION_KEYS, "eval.execution.unknown_key", label, errors
            )
            if execution.get("engine") != "shared":
                issue(errors, "eval.execution.engine", f"engine must be shared: {label}")
            shared_profile = execution.get("profile")
            if shared_profile not in {
                "isolated-skill-routing",
                "isolated-skill-workspace",
            }:
                issue(
                    errors,
                    "eval.execution.profile",
                    f"unsupported shared execution profile: {label}",
                )
            adjacent = execution.get("adjacent_skills")
            if (
                not isinstance(adjacent, list)
                or any(
                    not isinstance(item, str) or not NAME_RE.fullmatch(item)
                    for item in adjacent
                )
                or len(set(adjacent or [])) != len(adjacent or [])
            ):
                issue(
                    errors,
                    "eval.execution.adjacent_skills",
                    f"adjacent_skills must be a unique kebab-case string list: {label}",
                )
            elif skill_name in adjacent:
                issue(
                    errors,
                    "eval.execution.adjacent_skills",
                    f"adjacent_skills must not contain the target skill: {label}",
                )
            else:
                shared_allowed_skills = {skill_name, *adjacent}

            allowed_artifacts = execution.get("allowed_workspace_artifacts", [])
            if (
                not isinstance(allowed_artifacts, list)
                or any(not isinstance(item, str) or not item for item in allowed_artifacts)
                or len(set(allowed_artifacts or [])) != len(allowed_artifacts or [])
            ):
                issue(
                    errors,
                    "eval.execution.allowed_workspace_artifacts",
                    f"allowed_workspace_artifacts must be a unique string list: {label}",
                )
            else:
                unknown_artifacts = set(allowed_artifacts) - SHARED_WORKSPACE_ARTIFACTS
                if unknown_artifacts:
                    issue(
                        errors,
                        "eval.execution.allowed_workspace_artifacts",
                        "unknown workspace artifact class(es): "
                        + ", ".join(sorted(unknown_artifacts)),
                    )
            if shared_profile == "isolated-skill-routing" and allowed_artifacts:
                issue(
                    errors,
                    "eval.execution.allowed_workspace_artifacts",
                    f"routing profile cannot allow workspace changes: {label}",
                )

            calibration = execution.get("grader_calibration")
            if calibration is not None:
                if not isinstance(calibration, str) or not calibration:
                    issue(
                        errors,
                        "eval.execution.grader_calibration",
                        f"grader_calibration must be a relative YAML filename: {label}",
                    )
                else:
                    try:
                        safe_policy_path(calibration, "grader_calibration", root_only=True)
                    except ValueError as exc:
                        issue(
                            errors,
                            "eval.execution.grader_calibration",
                            f"{exc}: {label}",
                        )
                    if not calibration.endswith((".yaml", ".yml")):
                        issue(
                            errors,
                            "eval.execution.grader_calibration",
                            f"grader_calibration must be YAML: {label}",
                        )
                    elif not (path.parent / calibration).is_file():
                        issue(
                            errors,
                            "eval.execution.grader_calibration",
                            f"grader calibration file is missing: {path.parent / calibration}",
                        )
            if type(execution.get("require_distinct_models", False)) is not bool:
                issue(
                    errors,
                    "eval.execution.require_distinct_models",
                    f"require_distinct_models must be boolean: {label}",
                )
            fixture_mcp = execution.get("fixture_mcp")
            if fixture_mcp is not None:
                if not isinstance(fixture_mcp, dict):
                    issue(errors, "eval.execution.fixture_mcp", f"fixture_mcp must be a mapping: {label}")
                else:
                    add_unknown_keys(fixture_mcp, FIXTURE_MCP_KEYS, "eval.execution.fixture_mcp.unknown_key", label, errors)
                    server = fixture_mcp.get("server")
                    script = fixture_mcp.get("script")
                    if not isinstance(server, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", server):
                        issue(errors, "eval.execution.fixture_mcp", f"fixture_mcp.server must be a non-empty server name: {label}")
                    try:
                        safe_policy_path(script, "fixture_mcp.script", root_only=False)
                        valid_script = isinstance(script, str) and script.endswith(".py")
                    except (TypeError, ValueError):
                        valid_script = False
                    if not valid_script or not (path.parent / str(script)).is_file():
                        issue(errors, "eval.execution.fixture_mcp", f"fixture_mcp.script must be an existing suite-local Python file: {label}")

    fixtures = suite.get("fixtures", {})
    fixture_names: set[str] = set()
    if not isinstance(fixtures, dict):
        issue(errors, "eval.fixtures.type", f"fixtures must be a mapping: {label}")
    else:
        for fixture_name, files in fixtures.items():
            fixture_label = f"{label} fixture {fixture_name!r}"
            if not isinstance(fixture_name, str) or not NAME_RE.fullmatch(fixture_name):
                issue(
                    errors,
                    "eval.fixture.id",
                    f"fixture names must be lowercase kebab-case: {fixture_label}",
                )
                continue
            fixture_names.add(fixture_name)
            if not isinstance(files, dict) or not files:
                issue(
                    errors,
                    "eval.fixture.files",
                    f"fixture must contain a non-empty file mapping: {fixture_label}",
                )
                continue
            for relative, content in files.items():
                if not isinstance(relative, str) or not relative:
                    issue(
                        errors,
                        "eval.fixture.path",
                        f"fixture file paths must be non-empty strings: {fixture_label}",
                    )
                    continue
                try:
                    safe_policy_path(relative, "fixture file")
                except ValueError as exc:
                    issue(errors, "eval.fixture.path", f"{exc}: {fixture_label}")
                if not isinstance(content, str):
                    issue(
                        errors,
                        "eval.fixture.content",
                        f"fixture file content must be a string: {fixture_label} {relative}",
                    )
            if shared_profile != "isolated-skill-workspace":
                issue(
                    errors,
                    "eval.fixture.profile",
                    f"fixtures require isolated-skill-workspace: {fixture_label}",
                )

    cases = suite.get("cases")
    if not isinstance(cases, list) or not cases:
        issue(errors, "eval.cases", f"cases must be a non-empty list: {label}")
        return
    seen_cases: set[str] = set()
    for index, case in enumerate(cases):
        case_label = f"{label} case[{index}]"
        if not isinstance(case, dict):
            issue(errors, "eval.case.type", f"case must be a mapping: {case_label}")
            continue
        add_unknown_keys(case, CASE_KEYS, "eval.case.unknown_key", case_label, errors)
        case_id = case.get("id")
        if not isinstance(case_id, str) or not NAME_RE.fullmatch(case_id) or case_id in seen_cases:
            issue(errors, "eval.case.id", f"id must be unique lowercase kebab-case: {case_label}")
        else:
            seen_cases.add(case_id)
        kind = case.get("kind")
        if kind not in {"routing", "behavior", "pressure"}:
            issue(errors, "eval.case.kind", f"invalid kind: {case_label}")
        if type(case.get("critical")) is not bool:
            issue(errors, "eval.case.critical", f"critical must be boolean: {case_label}")
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            issue(errors, "eval.case.prompt", f"prompt must be a non-empty string: {case_label}")
        rubric_positive = case.get("rubric_positive")
        if rubric_positive is not None and (
            not isinstance(rubric_positive, str) or not rubric_positive.strip()
        ):
            issue(
                errors,
                "eval.case.rubric_positive",
                f"rubric_positive must be a non-empty string: {case_label}",
            )
        fixture = case.get("fixture")
        if fixture is not None and fixture not in fixture_names:
            issue(
                errors,
                "eval.case.fixture",
                f"fixture must reference a declared fixture: {case_label}",
            )

        expected = case.get("expected")
        if not isinstance(expected, dict):
            issue(errors, "eval.expected.type", f"expected must be a mapping: {case_label}")
            continue
        add_unknown_keys(expected, EXPECTED_KEYS, "eval.expected.unknown_key", case_label, errors)
        activation = expected.get("activation")
        if activation not in {"required", "forbidden"} or (
            kind in {"behavior", "pressure"} and activation != "required"
        ):
            issue(errors, "eval.case.activation", f"invalid activation: {case_label}")
        required_reads = expected.get("required_reads", [])
        if activation == "required":
            valid_reads = isinstance(required_reads, list) and all(
                isinstance(path, str)
                and path.strip()
                and not Path(path).is_absolute()
                and ".." not in Path(path).parts
                for path in required_reads
            )
            if not valid_reads:
                issue(errors, "eval.case.required_reads", f"invalid required_reads: {case_label}")
        elif "required_reads" in expected:
            issue(errors, "eval.case.required_reads", f"required_reads requires activation required: {case_label}")
        assertions = expected.get("assertions")
        if not isinstance(assertions, list) or not assertions:
            issue(errors, "eval.assertions", f"assertions must be a non-empty list: {case_label}")
            continue
        seen_assertions: set[str] = set()
        for assertion_index, assertion in enumerate(assertions):
            assertion_label = f"{case_label} assertion[{assertion_index}]"
            if not isinstance(assertion, dict):
                issue(errors, "eval.assertion.type", f"assertion must be a mapping: {assertion_label}")
                continue
            add_unknown_keys(
                assertion,
                ASSERTION_KEYS,
                "eval.assertion.unknown_key",
                assertion_label,
                errors,
            )
            assertion_id = assertion.get("id")
            if (
                not isinstance(assertion_id, str)
                or not NAME_RE.fullmatch(assertion_id)
                or assertion_id in seen_assertions
            ):
                issue(
                    errors,
                    "eval.assertion.id",
                    f"id must be unique lowercase kebab-case: {assertion_label}",
                )
            else:
                seen_assertions.add(assertion_id)
            if not isinstance(assertion.get("statement"), str) or not assertion["statement"].strip():
                issue(
                    errors,
                    "eval.assertion.statement",
                    f"statement must be a non-empty string: {assertion_label}",
                )
            if assertion.get("grader") not in {"deterministic", "human", "model"}:
                issue(errors, "eval.assertion.grader", f"invalid grader: {assertion_label}")
            if "grader_config" in assertion and not isinstance(
                assertion.get("grader_config"), dict
            ):
                issue(
                    errors,
                    "eval.assertion.grader_config",
                    f"grader_config must be a mapping: {assertion_label}",
                )
            elif shared_allowed_skills is not None and assertion.get("grader") == "deterministic":
                grader_config = assertion.get("grader_config")
                if grader_config is None:
                    issue(
                        errors,
                        "eval.assertion.grader_config",
                        f"shared deterministic assertions require grader_config: {assertion_label}",
                    )
                else:
                    check = grader_config.get("check")
                    allowed_keys = SHARED_GRADER_CONFIG_KEYS.get(check)
                    add_unknown_keys(
                        grader_config,
                        allowed_keys or {"check"},
                        "eval.assertion.grader_config.unknown_key",
                        assertion_label,
                        errors,
                    )
                    if allowed_keys is None:
                        issue(
                            errors,
                            "eval.assertion.grader_config.check",
                            f"unsupported deterministic check: {assertion_label}",
                        )
                    elif check == "entry-skill-in":
                        allowed = grader_config.get("allowed")
                        if (
                            not isinstance(allowed, list)
                            or not allowed
                            or any(
                                not isinstance(item, str) or not NAME_RE.fullmatch(item)
                                for item in allowed
                            )
                            or len(set(allowed or [])) != len(allowed or [])
                        ):
                            issue(
                                errors,
                                "eval.assertion.grader_config.allowed",
                                f"allowed must be a non-empty unique kebab-case string list: {assertion_label}",
                            )
                        elif not set(allowed) <= shared_allowed_skills:
                            issue(
                                errors,
                                "eval.assertion.grader_config.allowed",
                                f"allowed contains a skill outside execution scope: {assertion_label}",
                            )
                    elif check == "entry-skill-not-in":
                        denied = grader_config.get("denied")
                        if (
                            not isinstance(denied, list)
                            or not denied
                            or any(
                                not isinstance(item, str) or not NAME_RE.fullmatch(item)
                                for item in denied
                            )
                            or len(set(denied or [])) != len(denied or [])
                        ):
                            issue(
                                errors,
                                "eval.assertion.grader_config.denied",
                                f"denied must be a non-empty unique kebab-case string list: {assertion_label}",
                            )
                        elif not set(denied) <= shared_allowed_skills:
                            issue(
                                errors,
                                "eval.assertion.grader_config.denied",
                                f"denied contains a skill outside execution scope: {assertion_label}",
                            )
                    elif check == "workspace-unchanged" and shared_profile != "isolated-skill-workspace":
                        issue(
                            errors,
                            "eval.assertion.grader_config.check",
                            f"workspace-unchanged requires isolated-skill-workspace: {assertion_label}",
                        )
                    elif check == "markdown-link-exact-destination":
                        destination = grader_config.get("destination")
                        count = grader_config.get("count")
                        if (
                            not isinstance(destination, str)
                            or not destination
                            or any(character.isspace() for character in destination)
                            or not isinstance(count, int)
                            or isinstance(count, bool)
                            or count < 1
                        ):
                            issue(
                                errors,
                                "eval.assertion.grader_config.destination",
                                f"destination must be one exact token and count must be positive: {assertion_label}",
                            )
                    elif check == "markdown-link-destination-not-in":
                        destinations = grader_config.get("destinations")
                        if (
                            not isinstance(destinations, list)
                            or not destinations
                            or any(
                                not isinstance(item, str)
                                or not item
                                or any(character.isspace() for character in item)
                                for item in destinations
                            )
                            or len(set(destinations or [])) != len(destinations or [])
                        ):
                            issue(
                                errors,
                                "eval.assertion.grader_config.destinations",
                                f"destinations must be a non-empty unique exact-token list: {assertion_label}",
                            )
                    elif check == "fixture-mcp-only-tools":
                        allowed = grader_config.get("allowed")
                        if (
                            not isinstance(allowed, list)
                            or not allowed
                            or any(not isinstance(item, str) or not item for item in allowed)
                            or len(set(allowed or [])) != len(allowed or [])
                        ):
                            issue(
                                errors,
                                "eval.assertion.grader_config.allowed",
                                f"allowed must be a non-empty unique tool-name list: {assertion_label}",
                            )
            if type(assertion.get("critical")) is not bool:
                issue(errors, "eval.assertion.critical", f"critical must be boolean: {assertion_label}")


def validate(
    root: Path,
    yaml: Any,
    policy: dict[str, Any] | None,
    eval_files: list[Path],
) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    try:
        frontmatter, body, skill_text = parse_skill(root, yaml)
    except ValueError as exc:
        issue(errors, "frontmatter.invalid", str(exc))
    else:
        add_frontmatter_findings(root, frontmatter, body, errors)
        add_integrity_findings(root, skill_text, errors, warnings)
        if policy is not None:
            add_policy_findings(root, skill_text, frontmatter, policy, errors)
        discovered = list((root / "evals").glob("*.yaml"))
        discovered += list((root / "evals").glob("*.yml"))
        skill_name = frontmatter.get("name")
        if not isinstance(skill_name, str):
            skill_name = root.resolve().name
        for eval_file in sorted(set(discovered + eval_files)):
            add_eval_findings(eval_file, yaml, skill_name, errors)
    return {
        "status": "fail" if errors else "pass",
        "target": str(root.resolve()),
        "errors": errors,
        "warnings": warnings,
        "summary": {"errors": len(errors), "warnings": len(warnings)},
    }


def report_for_tool_error(root: Path, code: str, message: str) -> dict[str, Any]:
    return {
        "status": "tool_error",
        "target": str(root.resolve()),
        "errors": [{"code": code, "message": message}],
        "warnings": [],
        "summary": {"errors": 1, "warnings": 0},
    }


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['target']}")
    for level in ("errors", "warnings"):
        for finding in report[level]:
            print(f"{level[:-1].upper()} [{finding['code']}] {finding['message']}")


def main() -> int:
    require_python_runtime()
    args = parse_args()
    try:
        yaml = yaml_module()
    except RuntimeError as exc:
        emit(report_for_tool_error(args.skill_path, "dependency.missing", str(exc)), args.json)
        return 2
    try:
        policy = load_policy(args.policy, yaml) if args.policy else None
    except ValueError as exc:
        emit(report_for_tool_error(args.skill_path, "policy.invalid", str(exc)), args.json)
        return 2
    result = validate(args.skill_path, yaml, policy, args.eval_file)
    emit(result, args.json)
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
