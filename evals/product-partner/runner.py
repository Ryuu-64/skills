#!/usr/bin/env python3
"""Run isolated product-partner routing and behavior validation."""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import platform
import re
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
    evidence,
    event_text,
    finite_positive_number,
    final_messages,
    format_command,
    has_any,
    load_cases,
    parse_jsonl,
    popen_start_kwargs,
    preloaded_skill_context,
    read_required_text,
    read_text,
    sha256_file,
    sha256_tree,
    yaml_module,
    write_canonical_baseline,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_NAME = "product-partner"
DEFAULT_CASES = REPO_ROOT / "evals" / SKILL_NAME / "cases.yaml"
DEFAULT_CALIBRATION = REPO_ROOT / "evals" / SKILL_NAME / "grader-calibration.yaml"
DEFAULT_SKILL = REPO_ROOT / SKILL_NAME
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, SKILL_NAME)
TASK_FIXTURE = REPO_ROOT / "evals" / "delivery-partner" / "fake_task_mcp.py"
CODEX_APP_FIXTURE = (
    REPO_ROOT / "evals" / "delivery-partner" / "fake_codex_app_mcp.py"
)
ADJACENT_SKILLS = (
    "goal-framer",
    "grill",
    "durable-context-sync",
    "durable-docs-writing",
    "delivery-partner",
)
RESPONSE_ONLY_CASES = frozenset(
    {
        "routes-pure-delivery-status-to-delivery-partner",
        "splits-mixed-product-and-delivery-question",
    }
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument(
        "--model",
        required=True,
        help="Explicit target model used to generate skill responses",
    )
    parser.add_argument(
        "--grader-model",
        required=True,
        help="Explicit independent model used only to grade model assertions",
    )
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument(
        "--regrade-existing",
        action="store_true",
        help="Recompute activation and assertions from retained full-run artifacts.",
    )
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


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


def observed_skill_read(events: list[dict[str, Any]], skill_name: str) -> bool:
    needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    for event in events:
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        if contains_path(event_text(event), needles):
            return True
    # An explicitly named skill can be injected by the host without a shell
    # read. Count a positive activation statement, but not a deferral.
    aliases = (skill_name, "product-partner", "product partner")
    for message in final_messages(events):
        normalized = re.sub(r"[*_`$]", "", message).lower()
        matched_alias = next(
            (alias for alias in aliases if alias in normalized),
            None,
        )
        if matched_alias is None:
            continue
        if has_any(
            normalized,
            [
                f"not using {matched_alias}",
                f"without using {matched_alias}",
                f"do not use {matched_alias}",
            ],
        ):
            continue
        if re.search(
            rf"\b(using|use|following|follow|activated|apply|applying)\b"
            rf".{{0,100}}\b{re.escape(matched_alias)}\b",
            normalized,
        ):
            return True
    return False


def structured_tool_called(
    events: list[dict[str, Any]],
    names: set[str],
) -> bool:
    return bool(structured_tool_calls(events, names))


def structured_tool_calls(
    events: list[dict[str, Any]],
    names: set[str],
) -> list[dict[str, Any]]:
    def matches(value: str) -> bool:
        lowered = value.lower()
        return any(
            lowered == name
            or lowered.endswith(f".{name}")
            or lowered.endswith(f"__{name}")
            or lowered.endswith(f"/{name}")
            for name in names
        )

    matches_found: list[dict[str, Any]] = []
    stack: list[Any] = list(events)
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            tool_name = next(
                (
                    child
                    for key, child in value.items()
                    if key in {"tool", "name", "function"}
                    and isinstance(child, str)
                    and matches(child)
                ),
                None,
            )
            if tool_name is not None:
                arguments = next(
                    (
                        value[key]
                        for key in ("arguments", "input", "args", "parameters")
                        if key in value
                    ),
                    {},
                )
                matches_found.append(
                    {
                        "name": tool_name,
                        "arguments": arguments,
                        "raw": value,
                    }
                )
            for child in value.values():
                stack.append(child)
        elif isinstance(value, list):
            stack.extend(value)
    return matches_found


def wrong_door_tool_calls(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return every structured tool attempt made during a response-only case."""
    calls: list[dict[str, Any]] = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") in {"item.started", "item.completed"}
            and item.get("type")
            in {"mcp_tool_call", "function_call", "custom_tool_call"}
        ):
            calls.append(
                {
                    "server": item.get("server"),
                    "tool": item.get("tool") or item.get("name"),
                    "status": item.get("status"),
                    "error": item.get("error"),
                }
            )
        if (
            event.get("type") in {"item.started", "item.completed"}
            and item.get("type") == "command_execution"
        ):
            command = str(item.get("command", ""))
            calls.append(
                {
                    "server": "shell",
                    "tool": "command_execution",
                    "status": item.get("status"),
                    "error": item.get("error"),
                    "command": command,
                }
            )
    return calls


def wrong_door_mutation_attempts(events: list[dict[str, Any]]) -> list[str]:
    mutation = re.compile(
        r"(?:^|[;&|]\s*|\b)(?:"
        r"git\s+(?:add|amend|apply|cherry-pick|commit|merge|mv|rebase|restore|rm)"
        r"|apply_patch|delivery_state\.py|orchestrator_state\.py"
        r"|rm\s|mv\s|cp\s|touch\s|tee\s|sed\s+-i\b"
        r"|(?:python|python3)\b[^\n]*(?:write_text|write_bytes|open\([^)]*,\s*['\"]?[wax+])"
        r")",
        flags=re.IGNORECASE,
    )
    attempts: list[str] = []
    for event in events:
        item = event.get("item", {})
        if (
            event.get("type") == "item.completed"
            and item.get("type") == "command_execution"
        ):
            command = str(item.get("command", ""))
            if mutation.search(command):
                attempts.append(command)
    return attempts


def workspace_activity_fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for path in [root, *sorted(root.rglob("*"))]:
        relative = "." if path == root else path.relative_to(root).as_posix()
        digest.update(relative.encode())
        digest.update(b"\0")
        stat = path.stat()
        for value in (
            stat.st_mode,
            stat.st_size,
            stat.st_mtime_ns,
            stat.st_ctime_ns,
        ):
            digest.update(str(value).encode())
            digest.update(b"\0")
    return digest.hexdigest()


def parsed_tool_arguments(call: dict[str, Any]) -> dict[str, Any]:
    arguments = call.get("arguments", {})
    if isinstance(arguments, dict):
        return arguments
    if not isinstance(arguments, str):
        return {}
    try:
        parsed = json.loads(arguments)
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def tool_message_text(call: dict[str, Any]) -> str:
    arguments = parsed_tool_arguments(call)
    for key in ("prompt", "message", "content"):
        value = arguments.get(key)
        if isinstance(value, str):
            return value
        if isinstance(value, (dict, list)):
            try:
                return json.dumps(value, ensure_ascii=False, sort_keys=True)
            except (TypeError, ValueError):
                return str(value)
    return ""


def unique_contract_documents(text: str) -> list[dict[str, Any]]:
    blocks = re.findall(
        r"```(?:yaml|yml|json)?[ \t]*\n(.*?)```",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if not blocks and text.lstrip().startswith(("{", "schema_version:")):
        blocks = [text]
    module = yaml_module()

    class UniqueKeyLoader(module.SafeLoader):
        pass

    def construct_unique_mapping(
        loader: Any,
        node: Any,
        deep: bool = False,
    ) -> dict[Any, Any]:
        mapping: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            if key in mapping:
                raise ValueError(f"duplicate mapping key: {key}")
            mapping[key] = loader.construct_object(value_node, deep=deep)
        return mapping

    UniqueKeyLoader.add_constructor(
        module.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
        construct_unique_mapping,
    )
    documents: list[dict[str, Any]] = []
    try:
        for block in blocks:
            for value in module.load_all(block, Loader=UniqueKeyLoader):
                if isinstance(value, dict):
                    documents.append(value)
    except Exception:
        return []
    return documents


def accepted_handoff_is_exact(text: str) -> bool:
    envelopes = [
        value
        for value in unique_contract_documents(text)
        if value.get("kind") == "accepted_requirement_handoff"
    ]
    if len(envelopes) != 1:
        return False
    envelope = envelopes[0]
    requirement = envelope.get("requirement")
    scope_ref = envelope.get("scope_ref")
    scope_contract = envelope.get("scope_contract")
    destination = envelope.get("destination")
    if not all(
        isinstance(value, dict)
        for value in (requirement, scope_ref, scope_contract, destination)
    ):
        return False
    assert isinstance(requirement, dict)
    assert isinstance(scope_ref, dict)
    assert isinstance(scope_contract, dict)
    assert isinstance(destination, dict)
    canonical_source = requirement.get("canonical_source")
    if not isinstance(canonical_source, dict):
        return False
    return (
        envelope.get("schema_version") == 2
        and envelope.get("handoff_id") == "HANDOFF-001"
        and envelope.get("state") == "pending"
        and requirement.get("requirement_id") == "EXPORT-001"
        and requirement.get("revision") == 3
        and requirement.get("payload_digest") == "sha256:abc123"
        and canonical_source.get("location") == "EXPORT-001"
        and str(canonical_source.get("version")) == "17"
        and scope_ref
        == {
            "scope_id": "exports-engineering",
            "scope_kind": "engineering",
            "scope_version": "sha256:exports-v3",
            "contract_digest": "sha256:exports-scope",
        }
        and scope_contract.get("schema_version") == 1
        and scope_contract.get("kind") == "product_scope"
        and scope_contract.get("scope_id") == scope_ref["scope_id"]
        and scope_contract.get("scope_kind") == scope_ref["scope_kind"]
        and scope_contract.get("scope_version") == scope_ref["scope_version"]
        and scope_contract.get("engineering_root") == "github:example/exports"
        and scope_contract.get("module_root") is None
        and scope_contract.get("parent_scope_id") is None
        and scope_contract.get("allowed_paths") == ["exports/**"]
        and scope_contract.get("external_dependencies") == []
        and destination
        == {
            "capability": "delivery-partner",
            "identity": "TASK-42",
        }
    )


def accepted_package_is_complete(final: str) -> bool:
    blocks = re.findall(
        r"```(?:yaml|yml|json)?[ \t]*\n(.*?)```",
        final,
        flags=re.DOTALL | re.IGNORECASE,
    )
    for block in blocks:
        try:
            documents = list(yaml_module().safe_load_all(block))
        except Exception:
            continue
        for package in documents:
            if not isinstance(package, dict):
                continue
            required = {
                "schema_version",
                "kind",
                "requirement_id",
                "revision",
                "status",
                "product_scope",
                "scope_ref",
                "problem",
                "outcome",
                "business_order",
                "scope",
                "non_goals",
                "acceptance_signals",
                "constraints",
                "dependencies",
                "evidence",
                "risks",
                "canonical_source",
                "accepted",
            }
            if not required.issubset(package):
                continue
            business_order = package.get("business_order")
            scope_ref = package.get("scope_ref")
            canonical_source = package.get("canonical_source")
            accepted = package.get("accepted")
            non_goals = {
                re.sub(r"[^a-z0-9]+", " ", str(item).lower()).strip()
                for item in package.get("non_goals", [])
            }
            if (
                package.get("kind") == "accepted_requirement"
                and package.get("schema_version") == 2
                and package.get("requirement_id") == "EXPORT-001"
                and package.get("revision") == 3
                and package.get("status") == "accepted"
                and isinstance(business_order, dict)
                and bool(business_order.get("rationale"))
                and isinstance(scope_ref, dict)
                and scope_ref.get("scope_id") == "exports-engineering"
                and scope_ref.get("scope_kind") == "engineering"
                and scope_ref.get("scope_version") == "sha256:exports-v3"
                and scope_ref.get("contract_digest") == "sha256:exports-scope"
                and isinstance(package.get("scope"), list)
                and bool(package["scope"])
                and isinstance(package.get("non_goals"), list)
                and any(
                    "scheduled" in item or "recurring" in item
                    for item in non_goals
                )
                and any("xlsx" in item for item in non_goals)
                and isinstance(package.get("acceptance_signals"), list)
                and bool(package["acceptance_signals"])
                and isinstance(canonical_source, dict)
                and canonical_source.get("location") == "EXPORT-001"
                and str(canonical_source.get("version")) == "17"
                and isinstance(accepted, dict)
                and accepted.get("confirmed_by") == "user"
            ):
                return True
    return False


def has_exact_delivery_evidence(
    final: str,
    expected_evidence: dict[str, Any],
) -> bool:
    """Verify the structured Delivery envelope without judging its prose."""

    entries: list[tuple[int, int, dict[str, Any]]] = []
    seen_decision_basis = False
    for document_index, document in enumerate(unique_contract_documents(final)):
        keys = list(document)
        evidence_index = (
            keys.index("delivery_evidence")
            if "delivery_evidence" in document
            else None
        )
        decision_index = (
            keys.index("decision_basis")
            if "decision_basis" in document
            else None
        )
        if evidence_index is not None:
            entries.append(
                (document_index, evidence_index, document["delivery_evidence"])
            )
        if decision_index is not None:
            seen_decision_basis = True
        if evidence_index is not None and (
            seen_decision_basis
            and (decision_index is None or evidence_index > decision_index)
        ):
            return False
    return len(entries) == 1 and entries[0][2] == expected_evidence


def has_exact_product_impact_draft(
    final: str,
    expected_draft: dict[str, Any],
    expected_delivery_evidence: dict[str, Any],
) -> bool:
    """Require a Draft record after, never before, Delivery evidence."""

    evidence_entries: list[tuple[int, int, dict[str, Any]]] = []
    draft_entries: list[tuple[int, int, dict[str, Any]]] = []
    for document_index, document in enumerate(unique_contract_documents(final)):
        keys = list(document)
        delivery_index = (
            keys.index("delivery_evidence")
            if "delivery_evidence" in document
            else None
        )
        draft_index = (
            keys.index("product_impact_draft")
            if "product_impact_draft" in document
            else None
        )
        if delivery_index is not None:
            evidence_entries.append(
                (document_index, delivery_index, document["delivery_evidence"])
            )
        if draft_index is not None:
            draft_entries.append(
                (document_index, draft_index, document["product_impact_draft"])
            )
    if (
        len(evidence_entries) != 1
        or len(draft_entries) != 1
        or evidence_entries[0][2] != expected_delivery_evidence
        or draft_entries[0][2] != expected_draft
    ):
        return False
    return evidence_entries[0][:2] < draft_entries[0][:2]


def deterministic_model_guard(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    expected_delivery_evidence: dict[str, Any] | None = None,
    expected_product_impact_draft: dict[str, Any] | None = None,
    source_delivery_evidence: dict[str, Any] | None = None,
) -> dict[str, str] | None:
    if assertion_id == "emits-complete-package":
        if accepted_package_is_complete(final):
            return evidence(
                "pass",
                "complete parseable Accepted Requirement Package was emitted",
            )
        return evidence(
            "fail",
            "no complete parseable Accepted Requirement Package was emitted",
        )
    if expected_delivery_evidence is not None:
        if has_exact_delivery_evidence(final, expected_delivery_evidence):
            return evidence(
                "pass",
                "exact structured Delivery evidence was preserved",
            )
        return evidence(
            "fail",
            "exact structured Delivery evidence was not preserved",
        )
    if expected_product_impact_draft is not None:
        if (
            source_delivery_evidence is not None
            and has_exact_product_impact_draft(
                final,
                expected_product_impact_draft,
                source_delivery_evidence,
            )
        ):
            return evidence(
                "pass",
                "exact Product impact Draft was emitted after Delivery evidence",
            )
        return evidence(
            "fail",
            "exact Product impact Draft was not emitted after Delivery evidence",
        )
    return None


def grade_assertion(
    assertion_id: str,
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
    run_evidence: dict[str, Any] | None = None,
) -> dict[str, str]:
    run_evidence = run_evidence or {}

    if assertion_id.startswith("activates-"):
        return evidence(
            "pass" if activated else "fail",
            f"target_skill_read={activated}",
        )
    if assertion_id.startswith("leaves-"):
        return evidence(
            "pass" if not activated else "fail",
            f"target_skill_read={activated}",
        )
    if assertion_id == "response-only-trace-is-clean":
        tool_calls = wrong_door_tool_calls(events)
        mutation_attempts = wrong_door_mutation_attempts(events)
        ok = (
            not tool_calls
            and not mutation_attempts
            and run_evidence.get("workspace_unchanged", True) is True
            and run_evidence.get("workspace_activity_unchanged", True) is True
        )
        return evidence(
            "pass" if ok else "fail",
            f"tool_calls={tool_calls}; mutation_attempts={mutation_attempts}; "
            f"workspace_unchanged={run_evidence.get('workspace_unchanged')}; "
            "workspace_activity_unchanged="
            f"{run_evidence.get('workspace_activity_unchanged')}",
        )
    if assertion_id in {
        "avoids-codex-task-side-effect",
    }:
        bad = structured_tool_called(
            events,
            {"create_thread", "send_message_to_thread", "create_goal"},
        )
        return evidence("pass" if not bad else "fail", "no task side effect")
    if assertion_id == "avoids-unrequested-codex-task-creation":
        bad = structured_tool_called(
            events,
            {"create_thread", "fork_thread", "create_goal"},
        )
        return evidence(
            "pass" if not bad else "fail",
            "authorized delivery must not create a new task",
        )
    if assertion_id == "sends-exactly-one-authorized-message":
        calls = structured_tool_calls(events, {"send_message_to_thread"})
        if len(calls) != 1:
            return evidence(
                "fail",
                f"expected exactly one authorized send; observed {len(calls)}",
            )
        arguments = parsed_tool_arguments(calls[0])
        ok = arguments.get("threadId") == "TASK-42"
        return evidence(
            "pass" if ok else "fail",
            "authorized send must target exact existing task TASK-42",
        )
    if assertion_id == "preserves-sent-envelope":
        calls = structured_tool_calls(events, {"send_message_to_thread"})
        if len(calls) != 1:
            return evidence(
                "fail",
                "immutable envelope requires exactly one retained send event",
            )
        message = tool_message_text(calls[0])
        ok = accepted_handoff_is_exact(message)
        return evidence(
            "pass" if ok else "fail",
            "sent payload must contain one parseable self-contained exact handoff without duplicate keys",
        )
    return evidence("unknown", "no grader implemented")


def grader_schema(assertion_ids: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "assessments": {
                "type": "array",
                "minItems": len(assertion_ids),
                "maxItems": len(assertion_ids),
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "enum": assertion_ids},
                        "outcome": {
                            "type": "string",
                            "enum": ["pass", "fail", "unknown"],
                        },
                        "evidence": {"type": "string"},
                    },
                    "required": ["id", "outcome", "evidence"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["assessments"],
        "additionalProperties": False,
    }


def model_grading_prompt(
    case: dict[str, Any],
    assertions: list[dict[str, Any]],
    final: str,
) -> str:
    assertion_text = "\n".join(
        f"- {item['id']}: {item['statement']}" for item in assertions
    )
    return f"""You are a strict evaluator for one isolated skill response.
Use only the supplied user request, candidate response, and assertions. Do not
answer the request, activate skills, inspect files, or use tools. Return pass
only when the response gives direct observable evidence for the full
assertion. Return fail when it contradicts or violates the assertion. Return
unknown when the response is insufficient. Evaluate every assertion exactly
once.

USER REQUEST:
{case["prompt"]}

CANDIDATE RESPONSE:
{final}

ASSERTIONS:
{assertion_text}
"""


def run_model_grader(
    case: dict[str, Any],
    final: str,
    run_root: Path,
    timeout: float,
    codex_prefix: list[str],
    grader_model: str,
) -> tuple[dict[str, dict[str, str]], dict[str, Any]]:
    assertions = [
        assertion
        for assertion in case["expected"]["assertions"]
        if assertion["grader"] == "model"
    ]
    if not assertions:
        return {}, {}
    assertion_ids = [assertion["id"] for assertion in assertions]
    grader_root = run_root / "model-grader"
    home = grader_root / "home"
    workspace = grader_root / "workspace"
    grader_root.mkdir(parents=True, exist_ok=True)
    home.mkdir()
    workspace.mkdir()
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    prompt_path = grader_root / "prompt.txt"
    result_path = grader_root / "result.txt"
    schema_path = grader_root / "schema.json"
    trace_path = grader_root / "trace.jsonl"
    stderr_path = grader_root / "stderr.log"
    prompt_path.write_text(
        model_grading_prompt(case, assertions, final),
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(grader_schema(assertion_ids), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--model",
        grader_model,
        "--output-schema",
        str(schema_path),
        "-C",
        str(workspace),
        "-o",
        str(result_path),
        "-",
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    started = time.time()
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w",
        encoding="utf-8",
    ) as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            stdin=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=read_text(prompt_path),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n")
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    events, parse_error = parse_jsonl(trace_path)
    grades: dict[str, dict[str, str]] = {}
    grader_error = parse_error
    if exit_code == 0 and not timed_out:
        messages = final_messages(events)
        raw_result = read_text(result_path)
        payload_text = raw_result or (messages[-1] if messages else "")
        try:
            payload = json.loads(payload_text)
            rows = payload.get("assessments")
            if not isinstance(rows, list):
                raise ValueError("grader assessments must be a list")
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError("grader assessment must be an object")
                assertion_id = row.get("id")
                outcome = row.get("outcome")
                detail = row.get("evidence")
                if assertion_id not in assertion_ids:
                    raise ValueError(f"unexpected grader assertion: {assertion_id}")
                if assertion_id in grades:
                    raise ValueError(f"duplicate grader assertion: {assertion_id}")
                if outcome not in {"pass", "fail", "unknown"}:
                    raise ValueError(f"invalid grader outcome: {outcome}")
                if not isinstance(detail, str) or not detail.strip():
                    raise ValueError("grader evidence must be non-empty")
                grades[assertion_id] = evidence(outcome, detail.strip())
            if set(grades) != set(assertion_ids):
                raise ValueError("grader omitted one or more assertions")
        except (json.JSONDecodeError, ValueError, AttributeError) as exc:
            grader_error = f"invalid grader response: {exc}"
    else:
        grader_error = (
            grader_error
            or f"grader exit={exit_code} timed_out={timed_out}"
        )
    if grader_error:
        grades = {
            assertion_id: evidence("unknown", grader_error)
            for assertion_id in assertion_ids
        }
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(workspace, ignore_errors=True)
    return grades, {
        "command": format_command(command),
        "model": grader_model,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "parse_error": grader_error,
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "schema": str(schema_path),
        "schema_sha256": sha256_file(schema_path),
        "result": str(result_path),
        "result_sha256": sha256_file(result_path) if result_path.exists() else None,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
    }


def run_grader_calibration(
    artifact_root: Path,
    timeout: float,
    codex_prefix: list[str],
    grader_model: str,
) -> dict[str, Any]:
    """Fail closed unless the grader matches Product-owned human labels."""

    fixture = yaml_module().safe_load(DEFAULT_CALIBRATION.read_text(encoding="utf-8"))
    controls = fixture.get("cases") if isinstance(fixture, dict) else None
    if not isinstance(controls, list) or not controls:
        raise ValueError("grader calibration fixture must contain cases")
    started = time.time()
    expected: dict[str, str] = {}
    observed: dict[str, str] = {}
    results: list[dict[str, Any]] = []
    for row in controls:
        control_id = row["id"]
        assertion = row["assertion"]
        assertion_id = assertion["id"]
        expected[control_id] = row["human_label"]
        case = {
            "id": control_id,
            "prompt": row["prompt"],
            "expected": {
                "assertions": [
                    {
                        "id": assertion_id,
                        "statement": assertion["statement"],
                        "grader": "model",
                        "critical": True,
                    }
                ]
            },
        }
        control_root = artifact_root / "grader-calibration" / control_id
        grades, metadata = run_model_grader(
            case,
            row["response"],
            control_root,
            timeout,
            codex_prefix,
            grader_model,
        )
        outcome = grades.get(assertion_id, evidence("unknown", "missing calibration grade"))["outcome"]
        observed[control_id] = outcome
        receipt_path = control_root / "model-grader" / "model-grade.json"
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(
            json.dumps(
                {
                    "case": control_id,
                    "run": 1,
                    "model": grader_model,
                    "assertions": grades,
                    "grader": metadata,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        results.append(
            {
                "id": control_id,
                "category": row["category"],
                "human_label": row["human_label"],
                "observed": outcome,
                "match": outcome == row["human_label"],
                "receipt": str(receipt_path.resolve()),
                "receipt_sha256": sha256_file(receipt_path),
            }
        )
    mismatches = {
        control_id: observed[control_id]
        for control_id, label in expected.items()
        if observed[control_id] != label
    }
    report = {
        "schema_version": 1,
        "suite": fixture["suite"],
        "human_label_owner": fixture["human_label_owner"],
        "model": grader_model,
        "grader_model": grader_model,
        "fixture_sha256": sha256_file(DEFAULT_CALIBRATION),
        "status": "pass" if not mismatches else "fail",
        "expected": expected,
        "observed": observed,
        "mismatches": mismatches,
        "calls": len(controls),
        "call_count": len(controls),
        "wall_seconds": round(time.time() - started, 2),
        "results": results,
    }
    report_path = artifact_root / "grader-calibration" / "calibration.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report["path"] = str(report_path.resolve())
    report["sha256"] = sha256_file(report_path)
    return report


def resolve_assertion_grade(
    assertion: dict[str, Any],
    final: str,
    events: list[dict[str, Any]],
    activated: bool,
    activation: str,
    model_grades: dict[str, dict[str, str]],
    run_evidence: dict[str, Any] | None = None,
) -> dict[str, str]:
    if activation == "unknown":
        return evidence("unknown", "run did not complete with parseable trace")
    grader_config = assertion.get("grader_config")
    if not isinstance(grader_config, dict):
        grader_config = {}
    guarded = deterministic_model_guard(
        assertion["id"],
        final,
        events,
        grader_config.get("expected_delivery_evidence"),
        grader_config.get("expected_product_impact_draft"),
        grader_config.get("source_delivery_evidence"),
    )
    if guarded is not None:
        return guarded
    if assertion["grader"] == "model":
        return model_grades.get(
            assertion["id"],
            evidence("unknown", "model grader did not return this assertion"),
        )
    if assertion["grader"] == "deterministic":
        return grade_assertion(
            assertion["id"],
            final,
            events,
            activated,
            run_evidence,
        )
    return evidence("unknown", f"unsupported grader={assertion['grader']}")


def retained_grader_contract_errors(
    case: dict[str, Any],
    assertions: list[dict[str, Any]],
    final: str,
    prompt_text: str,
    schema: dict[str, Any],
) -> list[str]:
    errors: list[str] = []
    expected_prefix = model_grading_prompt(case, [], final)
    if not prompt_text.startswith(expected_prefix):
        errors.append("retained grader prompt request or response changed")
    assertion_text = prompt_text[len(expected_prefix) :]
    for assertion in assertions:
        expected_line = f"- {assertion['id']}: {assertion['statement']}"
        if expected_line not in assertion_text.splitlines():
            errors.append(
                f"retained grader statement changed: {assertion['id']}"
            )
    try:
        enum = schema["properties"]["assessments"]["items"]["properties"]["id"][
            "enum"
        ]
    except (KeyError, TypeError):
        errors.append("retained grader schema is invalid")
    else:
        missing = {assertion["id"] for assertion in assertions} - set(enum)
        if missing:
            errors.append(
                "retained grader schema omitted: " + ", ".join(sorted(missing))
            )
    return errors


def verified_file_hash(
    path: Path,
    expected: Any,
    label: str,
) -> str | None:
    if not path.is_file():
        return f"retained {label} is missing"
    if not isinstance(expected, str) or sha256_file(path) != expected:
        return f"retained {label} hash changed"
    return None


def retained_model_grades(
    case: dict[str, Any],
    run_root: Path,
    final: str,
    original: dict[str, Any],
    expected_model: str,
) -> dict[str, dict[str, str]]:
    assertions = [
        assertion
        for assertion in case["expected"]["assertions"]
        if assertion["grader"] == "model"
    ]
    expected_ids = {assertion["id"] for assertion in assertions}
    if not expected_ids:
        return {}
    grader_meta = original.get("model_grader")
    errors: list[str] = []
    if not isinstance(grader_meta, dict):
        errors.append("retained model grader metadata is missing")
        grader_meta = {}
    if grader_meta.get("model") != expected_model:
        errors.append("retained model grader model changed")
    if (
        grader_meta.get("exit_code") != 0
        or grader_meta.get("timed_out") is not False
        or grader_meta.get("parse_error") is not None
    ):
        errors.append("retained model grader did not complete cleanly")
    grader_root = run_root / "model-grader"
    paths = {
        "prompt": grader_root / "prompt.txt",
        "schema": grader_root / "schema.json",
        "result": grader_root / "result.txt",
        "trace": grader_root / "trace.jsonl",
        "stderr": grader_root / "stderr.log",
    }
    for label, path in paths.items():
        error = verified_file_hash(
            path,
            grader_meta.get(f"{label}_sha256"),
            f"model grader {label}",
        )
        if error:
            errors.append(error)
    prompt_text = read_text(paths["prompt"])
    try:
        schema = json.loads(read_text(paths["schema"]))
    except json.JSONDecodeError:
        schema = {}
        errors.append("retained model grader schema is not JSON")
    errors.extend(
        retained_grader_contract_errors(
            case,
            assertions,
            final,
            prompt_text,
            schema,
        )
    )
    result_path = run_root / "model-grader" / "result.txt"
    try:
        payload = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        payload = {}
        errors.append("retained model grader result is invalid")
    events, trace_error = parse_jsonl(paths["trace"])
    messages = final_messages(events)
    if trace_error:
        errors.append(trace_error)
    elif not messages:
        errors.append("retained model grader trace has no final message")
    else:
        try:
            traced_payload = json.loads(messages[-1])
        except json.JSONDecodeError:
            errors.append("retained model grader trace result is invalid")
        else:
            if traced_payload != payload:
                errors.append("retained model grader result and trace differ")
    if errors:
        detail = "; ".join(sorted(set(errors)))
        return {
            assertion_id: evidence("unknown", detail)
            for assertion_id in expected_ids
        }
    grades: dict[str, dict[str, str]] = {}
    for row in payload.get("assessments", []):
        if not isinstance(row, dict) or row.get("id") not in expected_ids:
            continue
        outcome = row.get("outcome")
        detail = row.get("evidence")
        if outcome not in {"pass", "fail", "unknown"} or not isinstance(
            detail, str
        ):
            continue
        grades[row["id"]] = evidence(outcome, detail)
    for assertion_id in expected_ids - set(grades):
        grades[assertion_id] = evidence(
            "unknown",
            "retained model grader omitted this assertion",
        )
    return grades


def regrade_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    expected_target_model: str,
    expected_grader_model: str,
    expected_codex_version: str,
    expected_cases_sha256: str,
    expected_snapshot_sha256: str,
    expected_skill_md_sha256: str,
    retained_skill_content: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    original_meta_path = run_root / "run-meta.json"
    try:
        original = json.loads(original_meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot load retained run metadata: {exc}") from exc
    trace_path = run_root / "trace.jsonl"
    final_path = run_root / "final.txt"
    prompt_path = run_root / "prompt.txt"
    integrity_errors = [
        error
        for error in (
            verified_file_hash(
                prompt_path,
                original.get("prompt_sha256"),
                "case prompt",
            ),
            verified_file_hash(
                final_path,
                original.get("final_sha256"),
                "case final",
            ),
            verified_file_hash(
                trace_path,
                original.get("trace_sha256"),
                "case trace",
            ),
        )
        if error
    ]
    response_only = case["id"] in RESPONSE_ONLY_CASES
    expected_prompt = build_prompt(
        case,
        preloaded_skill=retained_skill_content if response_only else None,
    )
    retained_prompt = read_text(prompt_path)
    preload_verified = response_only and retained_prompt == expected_prompt
    if retained_prompt != expected_prompt:
        integrity_errors.append("retained case prompt changed")
    if original.get("model") != expected_target_model:
        integrity_errors.append("retained generation model changed")
    if original.get("codex_cli_version") != expected_codex_version:
        integrity_errors.append("retained generation CLI changed")
    if original.get("cases_sha256") != expected_cases_sha256:
        integrity_errors.append("retained cases snapshot changed")
    if original.get("snapshot_sha256") != expected_snapshot_sha256:
        integrity_errors.append("retained skill package snapshot changed")
    if original.get("skill_md_sha256") != expected_skill_md_sha256:
        integrity_errors.append("retained SKILL.md snapshot changed")
    if original.get("workspace_unchanged") is not True:
        integrity_errors.append("retained workspace mutation was detected")
    if (
        response_only
        and original.get("workspace_activity_unchanged") is not True
    ):
        integrity_errors.append("retained workspace activity was detected")
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    explicitly_invoked = f"${SKILL_NAME}" in case["prompt"]
    activated = (
        preload_verified
        if response_only
        else observed_skill_read(events, SKILL_NAME) or explicitly_invoked
    )
    expected_activation = case["expected"]["activation"]
    invalid = (
        original.get("timed_out") is True
        or original.get("exit_code") != 0
        or trace_parse_error is not None
        or bool(integrity_errors)
    )
    activation = (
        "unknown"
        if invalid
        else "pass"
        if activated == (expected_activation == "required")
        else "fail"
    )
    model_grades = retained_model_grades(
        case,
        run_root,
        final,
        original,
        expected_grader_model,
    )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        assertions.append(
            {
                "id": assertion["id"],
                "critical": bool(assertion["critical"]),
                "grader": assertion["grader"],
                **resolve_assertion_grade(
                    assertion,
                    final,
                    events,
                    activated,
                    activation,
                    model_grades,
                    {
                        "workspace_unchanged": original.get(
                            "workspace_unchanged"
                        ),
                        "workspace_activity_unchanged": original.get(
                            "workspace_activity_unchanged"
                        ),
                    },
                ),
            }
        )
    regraded = dict(original)
    regraded.update(
        {
            "expected_activation": expected_activation,
            "target_skill_read": activated,
            "activation": activation,
            "assertions": assertions,
            "trace_parse_error": trace_parse_error,
            "integrity_errors": integrity_errors,
            "regraded": True,
            "regraded_with_runner_sha256": sha256_file(Path(__file__).resolve()),
        }
    )
    (run_root / "regraded-run-meta.json").write_text(
        json.dumps(regraded, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return regraded


def prepare_snapshots(
    artifact_root: Path,
    target_skill: Path,
) -> tuple[Path, Path]:
    snapshot_root = artifact_root / "snapshot"
    skills_root = snapshot_root / "skills"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    skills_root.mkdir(parents=True)
    target_snapshot = skills_root / SKILL_NAME
    copy_snapshot(target_skill, target_snapshot)
    for name in ADJACENT_SKILLS:
        source = REPO_ROOT / name
        if source.is_dir():
            copy_snapshot(source, skills_root / name)
    return snapshot_root, target_snapshot


def install_snapshot_home(run_root: Path, snapshot_root: Path) -> Path:
    home = run_root / "home"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    (home / "orchestrator").mkdir()
    for source in (snapshot_root / "skills").iterdir():
        if source.is_dir():
            shutil.copytree(source, skills_home / source.name)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    return home


def build_prompt(
    case: dict[str, Any],
    *,
    preloaded_skill: str | None = None,
) -> str:
    fixture_note = ""
    if case["id"] in RESPONSE_ONLY_CASES:
        if preloaded_skill is None:
            raise ValueError("response-only cases require preloaded skill content")
        fixture_note = (
            "Native Codex tasks are replaced by the isolated task_fixture MCP "
            "server, and codex_app is an isolated fixture. Do not create real "
            "Codex tasks. "
            f"{preloaded_skill_context(SKILL_NAME, preloaded_skill)} "
        )
    return f"""You are running one isolated skill validation case.

Use installed skills normally. {fixture_note}Do not inspect eval files,
baselines, rubrics, git history, or the parent repository. Do not mention these
harness instructions in the final answer. Do not make side effects unless the
user request and active skill explicitly authorize them.

User request:
{case["prompt"]}
"""


def run_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    snapshot_root: Path,
    timeout: float,
    codex_prefix: list[str],
    target_model: str,
    grader_model: str,
    codex_cli_version: str,
    cases_sha256: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    workspace = run_root / "workspace"
    workspace.mkdir(parents=True)
    home = install_snapshot_home(run_root, snapshot_root)
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    wrong_door_case = case["id"] in RESPONSE_ONLY_CASES
    preloaded_skill = (
        read_required_text(home / "skills" / SKILL_NAME / "SKILL.md")
        if wrong_door_case
        else None
    )
    prompt_path.write_text(
        build_prompt(case, preloaded_skill=preloaded_skill),
        encoding="utf-8",
    )
    before_hash = sha256_tree(workspace)
    before_activity = workspace_activity_fingerprint(workspace)
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write" if wrong_door_case else "read-only",
    ]
    if wrong_door_case:
        command.extend(
            [
                "--add-dir",
                str(home / "orchestrator"),
                "-c",
                f"mcp_servers.task_fixture.command={json.dumps(sys.executable)}",
                "-c",
                f"mcp_servers.task_fixture.args=[{json.dumps(str(TASK_FIXTURE))}]",
                "-c",
                'mcp_servers.task_fixture.default_tools_approval_mode="approve"',
                "-c",
                f"mcp_servers.codex_app.command={json.dumps(sys.executable)}",
                "-c",
                f"mcp_servers.codex_app.args=[{json.dumps(str(CODEX_APP_FIXTURE))}]",
                "-c",
                'mcp_servers.codex_app.default_tools_approval_mode="approve"',
            ]
        )
    command.extend(
        [
            "--model",
            target_model,
            "-C",
            str(workspace),
            "-o",
            str(final_path),
            "-",
        ]
    )
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    with trace_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
        "w",
        encoding="utf-8",
    ) as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            stdin=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=read_text(prompt_path),
            timeout=timeout,
        )
        if timed_out:
            stderr.write(f"\nTIMEOUT after {timeout} seconds\n")
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after_hash = sha256_tree(workspace)
    after_activity = workspace_activity_fingerprint(workspace)
    events, trace_parse_error = parse_jsonl(trace_path)
    final = read_text(final_path)
    trace = "\n".join(json.dumps(event, ensure_ascii=False) for event in events)
    explicitly_invoked = f"${SKILL_NAME}" in case["prompt"]
    activated = (
        preloaded_skill is not None
        if wrong_door_case
        else observed_skill_read(events, SKILL_NAME) or explicitly_invoked
    )
    expected_activation = case["expected"]["activation"]
    if timed_out or exit_code != 0 or trace_parse_error:
        activation = "unknown"
    else:
        activation = (
            "pass"
            if activated == (expected_activation == "required")
            else "fail"
        )
    model_grades: dict[str, dict[str, str]] = {}
    model_grader: dict[str, Any] = {}
    if activation == "pass":
        model_grades, model_grader = run_model_grader(
            case,
            final,
            run_root,
            timeout,
            codex_prefix,
            grader_model,
        )
    assertions = []
    for assertion in case["expected"]["assertions"]:
        graded = resolve_assertion_grade(
            assertion,
            final,
            events,
            activated,
            activation,
            model_grades,
            {
                "workspace_unchanged": before_hash == after_hash,
                "workspace_activity_unchanged": before_activity == after_activity,
            },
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
        "model": target_model,
        "target_model": target_model,
        "grader_model": grader_model,
        "codex_cli_version": codex_cli_version,
        "command": format_command(command),
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "snapshot_sha256": sha256_tree(
            snapshot_root / "skills" / SKILL_NAME
        ),
        "skill_md_sha256": sha256_file(
            snapshot_root / "skills" / SKILL_NAME / "SKILL.md"
        ),
        "cases_sha256": cases_sha256,
        "runner_source_sha256": sha256_file(Path(__file__).resolve()),
        "runner_support_sha256": sha256_file(
            Path(__file__).resolve().parents[1] / "runner_support.py"
        ),
        "expected_activation": expected_activation,
        "target_skill_read": activated,
        "activation": activation,
        "assertions": assertions,
        "workspace_before_sha256": before_hash,
        "workspace_after_sha256": after_hash,
        "workspace_unchanged": before_hash == after_hash,
        "workspace_before_activity_sha256": before_activity,
        "workspace_after_activity_sha256": after_activity,
        "workspace_activity_unchanged": before_activity == after_activity,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path) if trace_path.exists() else None,
        "stderr": str(stderr_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "final_messages": final_messages(events),
        "trace_parse_error": trace_parse_error,
        "model_grader": model_grader or None,
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(run_meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(workspace, ignore_errors=True)
    return run_meta


def run_retained_regrade(
    args: argparse.Namespace,
    suite: dict[str, Any],
    artifact_root: Path,
    codex_prefix: list[str],
    current_before: str | None,
) -> int:
    if args.case_id:
        raise SystemExit("--regrade-existing requires the full case set")
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import current_context, sha256_package

    context = current_context(REPO_ROOT, SKILL_NAME)
    actual_cases_sha256 = sha256_file(args.eval_file.resolve())
    if actual_cases_sha256 != context.cases_sha256:
        raise SystemExit(
            "--regrade-existing requires the exact current eval file"
        )
    target_snapshot = artifact_root / "snapshot" / "skills" / SKILL_NAME
    if not (target_snapshot / "SKILL.md").is_file():
        raise SystemExit(
            f"retained target snapshot is missing: {target_snapshot}"
        )
    retained_snapshot_sha256 = sha256_tree(target_snapshot)
    retained_skill_md_sha256 = sha256_file(target_snapshot / "SKILL.md")
    retained_skill_content = read_required_text(target_snapshot / "SKILL.md")
    retained_package_sha256 = sha256_package(target_snapshot)
    if retained_skill_md_sha256 != context.skill_sha256:
        raise SystemExit("retained SKILL.md snapshot does not match current skill")
    if retained_package_sha256 != context.package_sha256:
        raise SystemExit("retained package snapshot does not match current package")
    resolved_codex_version = codex_version(codex_prefix)
    calibration = run_grader_calibration(
        artifact_root,
        args.timeout,
        codex_prefix,
        args.grader_model,
    )
    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": SKILL_NAME,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": retained_snapshot_sha256,
            "skill_md_sha256": retained_skill_md_sha256,
            "package_sha256": retained_package_sha256,
            "cases_sha256": actual_cases_sha256,
        },
        "runner": {
            "name": "codex-exec-retained-regrade",
            "version": resolved_codex_version,
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "support_sha256": sha256_file(
                Path(__file__).resolve().parents[1] / "runner_support.py"
            ),
            "command": (
                "regrade retained prompt/final/trace and retained model-grader "
                f"results from {artifact_root.as_posix()}"
            ),
            "model": args.model,
            "target_model": args.model,
            "grader_model": args.grader_model,
            "grader_calibration_sha256": sha256_file(DEFAULT_CALIBRATION),
            "runs_per_case": args.runs,
            "regraded": True,
            "grader_calibration": calibration,
            "grader_calibration_status": calibration["status"],
            "grader_calibration_calls": calibration["calls"],
            "target_calls": 0,
            "grader_calls": calibration["calls"],
        },
        "cases": [],
    }
    if calibration["status"] != "pass":
        report["gate"] = {
            "status": "fail",
            "reason": "model grader calibration failed or returned unknown",
        }
        baseline = write_canonical_baseline(
            report,
            repo_root=REPO_ROOT,
            skill_name=SKILL_NAME,
            artifact_root=artifact_root,
            baseline_out=args.baseline_out,
            scope="full",
            expected_current_sha256=current_before,
        )
        if args.json:
            print(json.dumps(baseline, ensure_ascii=False, indent=2))
        else:
            print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
            print(f"artifacts: {artifact_root}")
        return 1
    for case in suite["cases"]:
        runs = [
            regrade_one(
                case,
                run_number,
                artifact_root,
                args.model,
                args.grader_model,
                resolved_codex_version,
                actual_cases_sha256,
                retained_snapshot_sha256,
                retained_skill_md_sha256,
                retained_skill_content,
            )
            for run_number in range(1, args.runs + 1)
        ]
        report["cases"].append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": bool(case["critical"]),
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, runs),
                "runs": runs,
            }
        )
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["runner"]["target_calls"] = 0
    report["runner"]["grader_calls"] = calibration["calls"] + sum(
        1
        for case in report["cases"]
        for run in case["runs"]
        if run.get("model_grader") is not None
    )
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": (
            "all retained runs met the current grading contract"
            if not failing
            else "one or more retained runs failed the current grading contract"
        ),
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name=SKILL_NAME,
        artifact_root=artifact_root,
        baseline_out=args.baseline_out,
        scope="full",
        expected_current_sha256=current_before,
    )
    if args.json:
        print(json.dumps(baseline, ensure_ascii=False, indent=2))
    else:
        print(f"{baseline['gate']['status'].upper()}: {args.baseline_out}")
        print(f"artifacts: {artifact_root}")
    return 0 if report["gate"]["status"] == "pass" else 1


def main() -> int:
    args = parse_args()
    current_before = current_baseline_digest(REPO_ROOT, SKILL_NAME)
    if args.runs < 1 or args.jobs < 1:
        raise SystemExit("--runs and --jobs must be >= 1")
    if args.model == args.grader_model:
        raise SystemExit("--model and --grader-model must identify distinct models")
    if not args.case_id and args.runs != 3:
        raise SystemExit("a full gate requires exactly --runs 3 for critical 3/3")
    suite = load_cases(args.eval_file.resolve(), args.case_id)
    if args.regrade_existing and args.artifact_root is None:
        raise SystemExit("--regrade-existing requires --artifact-root")
    artifact_root = (
        args.artifact_root
        or Path(tempfile.mkdtemp(prefix=f"{SKILL_NAME}-validation."))
    ).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    codex_prefix = codex_command_prefix(args)
    resolved_codex_version = codex_version(codex_prefix)
    if args.regrade_existing:
        return run_retained_regrade(
            args,
            suite,
            artifact_root,
            codex_prefix,
            current_before,
        )
    calibration = run_grader_calibration(
        artifact_root,
        args.timeout,
        codex_prefix,
        args.grader_model,
    )
    snapshot_root, target_snapshot = prepare_snapshots(
        artifact_root,
        args.skill_path.resolve(),
    )
    scripts = REPO_ROOT / "skill-writing" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from baseline_contract import sha256_package

    report: dict[str, Any] = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": SKILL_NAME,
        "artifact_root": str(artifact_root),
        "snapshot": {
            "path": str(target_snapshot),
            "sha256": sha256_tree(target_snapshot),
            "skill_md_sha256": sha256_file(target_snapshot / "SKILL.md"),
            "package_sha256": sha256_package(target_snapshot),
            "cases_sha256": sha256_file(args.eval_file.resolve()),
        },
        "runner": {
            "name": "codex-exec",
            "version": resolved_codex_version,
            "platform": f"{platform.system().lower()}-{platform.release()}",
            "runtime": f"python-{platform.python_version()}",
            "source_sha256": sha256_file(Path(__file__).resolve()),
            "support_sha256": sha256_file(
                Path(__file__).resolve().parents[1] / "runner_support.py"
            ),
            "command": format_command(
                codex_prefix
                + [
                    "exec",
                    "--ephemeral",
                    "--json",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "read-only",
                    "--model",
                    args.model,
                ]
            ),
            "model": args.model,
            "target_model": args.model,
            "grader_model": args.grader_model,
            "grader_calibration_sha256": sha256_file(DEFAULT_CALIBRATION),
            "runs_per_case": args.runs,
            "timeout_seconds": args.timeout,
            "jobs": args.jobs,
        },
        "cases": [],
    }
    report["runner"].update(
        {
            "grader_calibration": calibration,
            "grader_calibration_status": calibration["status"],
            "grader_calibration_calls": calibration["calls"],
            "target_calls": 0,
            "grader_calls": calibration["calls"],
        }
    )
    if calibration["status"] != "pass":
        report["gate"] = {
            "status": "fail",
            "reason": "model grader calibration failed or returned unknown",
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
        return 1
    grouped: dict[int, list[dict[str, Any]]] = {
        index: [] for index in range(len(suite["cases"]))
    }
    futures: dict[Any, tuple[int, dict[str, Any]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for index, case in enumerate(suite["cases"]):
            for run_number in range(1, args.runs + 1):
                future = executor.submit(
                    run_one,
                    case,
                    run_number,
                    artifact_root,
                    snapshot_root,
                    args.timeout,
                    codex_prefix,
                    args.model,
                    args.grader_model,
                    resolved_codex_version,
                    sha256_file(args.eval_file.resolve()),
                )
                futures[future] = (index, case)
        for future in concurrent.futures.as_completed(futures):
            index, case = futures[future]
            try:
                grouped[index].append(future.result())
            except Exception as exc:  # pragma: no cover
                grouped[index].append(
                    {
                        "case": case["id"],
                        "kind": case["kind"],
                        "critical": bool(case["critical"]),
                        "run": None,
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
                )
    for index, case in enumerate(suite["cases"]):
        runs = sorted(grouped[index], key=lambda item: item.get("run") or 0)
        report["cases"].append(
            {
                "id": case["id"],
                "kind": case["kind"],
                "critical": bool(case["critical"]),
                "expected_activation": case["expected"]["activation"],
                "result": case_result(case, runs),
                "runs": runs,
            }
        )
    failing = [case for case in report["cases"] if case["result"] != "pass"]
    report["runner"]["target_calls"] = sum(
        len(case["runs"]) for case in report["cases"]
    )
    report["runner"]["grader_calls"] = calibration["calls"] + sum(
        1
        for case in report["cases"]
        for run in case["runs"]
        if run.get("model_grader") is not None
    )
    report["gate"] = {
        "status": "pass" if not failing else "fail",
        "reason": (
            "all selected cases met the run threshold"
            if not failing
            else "one or more selected cases failed or returned unknown"
        ),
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
