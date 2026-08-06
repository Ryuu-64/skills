#!/usr/bin/env python3
"""Validate an Agent Skill, repository policy, and portable eval case schema."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .common import IDENTIFIER_RE, issue, load_yaml, safe_relative_path
from . import document
from . import policy as repository_policy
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
                            not isinstance(item, str) or not IDENTIFIER_RE.fullmatch(item)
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
                        safe_relative_path(calibration, "grader_calibration", root_only=True)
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
                        safe_relative_path(script, "fixture_mcp.script", root_only=False)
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
            if not isinstance(fixture_name, str) or not IDENTIFIER_RE.fullmatch(fixture_name):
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
                    safe_relative_path(relative, "fixture file")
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
        if not isinstance(case_id, str) or not IDENTIFIER_RE.fullmatch(case_id) or case_id in seen_cases:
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
                or not IDENTIFIER_RE.fullmatch(assertion_id)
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
                                not isinstance(item, str) or not IDENTIFIER_RE.fullmatch(item)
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
                                not isinstance(item, str) or not IDENTIFIER_RE.fullmatch(item)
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
        frontmatter, body, skill_text = document.parse_skill(root, yaml)
    except ValueError as exc:
        issue(errors, "frontmatter.invalid", str(exc))
    else:
        document.add_frontmatter_findings(root, frontmatter, body, errors)
        document.add_integrity_findings(root, skill_text, errors, warnings)
        if policy is not None:
            repository_policy.add_findings(
                root, skill_text, frontmatter, policy, errors, document.direct_references
            )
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
