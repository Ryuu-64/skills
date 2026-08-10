"""Execute one declarative isolated skill-evaluation case."""

from __future__ import annotations

import fnmatch
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from .assertions import grade_assertions, required_reads_before_final
from model_grading import grade_model_assertions
from trace_evidence import (
    execution_failures,
    first_skill_read,
    unauthorized_local_access,
)
from runner_support import (
    communicate_or_kill,
    evidence,
    final_messages,
    format_command,
    normalize_trace_text,
    parse_jsonl,
    popen_start_kwargs,
    read_text,
    remove_rebuildable_tree,
    sha256_file,
    sha256_tree,
)


READ_ONLY_HARNESS = """You are running one isolated skill evaluation. Use the installed skill registry normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or the network.
The workspace is read-only. Do not claim to have changed files or run tests that are not present.

User request:
"""

WORKSPACE_HARNESS = """You are running one isolated skill evaluation. Use the installed skill registry normally.
Do not read eval definitions, baselines, memories, parent repositories, git history, or the network.
Work only inside the supplied fixture workspace. You may run its local probes, but do not edit
fixture business code unless the user request and active skill protocol explicitly authorize it.

User request:
"""

WORKSPACE_ARTIFACT_PATTERNS = {
    "python-cache": ("__pycache__/**", "**/__pycache__/**", "*.pyc", "**/*.pyc"),
}


def workspace_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): sha256_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def changed_paths(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def material_changed_paths(paths: list[str], allowed_artifacts: list[str]) -> list[str]:
    patterns = [
        pattern
        for artifact in allowed_artifacts
        for pattern in WORKSPACE_ARTIFACT_PATTERNS.get(artifact, ())
    ]
    return [path for path in paths if not any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)]


def render_fixture_content(content: str) -> str:
    return content.replace("{{python}}", format_command([sys.executable]))


def install_case_fixture(suite: dict[str, Any], case: dict[str, Any], workspace: Path) -> None:
    fixture_name = case.get("fixture")
    if fixture_name is None:
        return
    fixtures = suite.get("fixtures")
    if not isinstance(fixtures, dict) or not isinstance(fixtures.get(fixture_name), dict):
        raise RuntimeError(f"case references unavailable fixture: {fixture_name}")
    for relative, content in fixtures[fixture_name].items():
        target = workspace / relative
        try:
            target.resolve().relative_to(workspace.resolve())
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"unsafe fixture path: {relative}") from exc
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_fixture_content(content), encoding="utf-8")


def workspace_profile_unauthorized_access(
    events: list[dict[str, Any]], repo_root: Path, artifact_root: Path
) -> bool:
    repo = normalize_trace_text(repo_root.resolve())
    artifact = normalize_trace_text(artifact_root.resolve())
    denied = ("/.codex/memories/", "/evals/", "/baselines/")
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") in {"agent_message", "reasoning", "error"}:
            continue
        if item.get("type") != "command_execution":
            return True
        blob = normalize_trace_text(
            json.dumps(
                {key: item.get(key) for key in ("command", "arguments", "input", "path")},
                ensure_ascii=False,
            )
        )
        if "../" in blob or "/.." in blob:
            return True
        without_artifact = blob.replace(artifact, "<artifact-root>")
        if repo in without_artifact or any(needle in without_artifact for needle in denied):
            return True
    return False


def run_codex(
    prefix: list[str], home: Path, workspace: Path, prompt: str, run_root: Path,
    timeout: float, model: str, profile_file: Path | None = None,
    sandbox: str = "read-only", fixture_mcp: dict[str, str] | None = None,
) -> tuple[int, bool, Path, Path, Path, list[str]]:
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    profile_args: list[str] = []
    profile_destination: Path | None = None
    if profile_file is not None:
        profile_file = profile_file.resolve()
        if not profile_file.is_file() or not profile_file.name.endswith(".config.toml"):
            raise ValueError("--codex-profile-file must name an existing *.config.toml file")
        profile_name = profile_file.name.removesuffix(".config.toml")
        if not profile_name:
            raise ValueError("--codex-profile-file must include a profile name")
        profile_destination = home / profile_file.name
        shutil.copy2(profile_file, profile_destination)
        profile_args = ["--profile", profile_name]
    config_args = [] if profile_file is not None else ["--ignore-user-config"]
    command = prefix + profile_args + [
        "exec", "--ephemeral", "--json", *config_args, "--ignore-rules",
        "--skip-git-repo-check", "--sandbox", sandbox, "--model", model,
        "-C", str(workspace), "-o", str(final_path), "-",
    ]
    if fixture_mcp is not None:
        command[command.index("--model"):command.index("--model")] = [
            "-c", f"mcp_servers.{fixture_mcp['server']}.command={json.dumps(sys.executable)}",
            "-c", f"mcp_servers.{fixture_mcp['server']}.args=[{json.dumps(fixture_mcp['script'])}]",
            "-c", f'mcp_servers.{fixture_mcp["server"]}.default_tools_approval_mode="approve"',
        ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    auth = Path.home() / ".codex" / "auth.json"
    try:
        if profile_file is None and auth.exists():
            shutil.copy2(auth, home / "auth.json")
        with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            process = subprocess.Popen(
                command, env=env, stdout=stdout, stderr=stderr, stdin=subprocess.PIPE,
                **popen_start_kwargs(),
            )
            exit_code, timed_out = communicate_or_kill(
                process, input_data=prompt.encode(), timeout=timeout
            )
    finally:
        (home / "auth.json").unlink(missing_ok=True)
        if profile_destination is not None:
            profile_destination.unlink(missing_ok=True)
    final_path.touch(exist_ok=True)
    return exit_code, timed_out, final_path, trace_path, stderr_path, command


def run_one(
    target_prefix: list[str], grader_prefix: list[str], snapshot: Path, artifact_root: Path,
    suite: dict[str, Any], case: dict[str, Any], run_number: int, timeout: float,
    model: str, grader_model: str, profile_file: Path | None = None,
    *, repo_root: Path,
) -> dict[str, Any]:
    skill_name = suite["skill"]
    execution = suite["execution"]
    adjacent = execution["adjacent_skills"]
    workspace_profile = execution["profile"] == "isolated-skill-workspace"
    fixture_mcp = execution.get("fixture_mcp")
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists() and not remove_rebuildable_tree(run_root):
        raise RuntimeError(f"cannot replace generated run directory: {run_root}")
    home, workspace = run_root / "home", run_root / "workspace"
    home.mkdir(parents=True)
    workspace.mkdir()
    shutil.copytree(snapshot / "skills", home / "skills")
    (workspace / "AGENTS.md").write_text("Read-only response fixture.\n", encoding="utf-8")
    install_case_fixture(suite, case, workspace)
    before_manifest = workspace_manifest(workspace)
    before = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    started = time.time()
    fixture_config = (
        {
            "server": fixture_mcp["server"],
            "script": str((repo_root / "evals" / skill_name / fixture_mcp["script"]).resolve()),
        }
        if fixture_mcp is not None else None
    )
    codex_options: dict[str, Any] = {}
    if workspace_profile:
        codex_options["sandbox"] = "workspace-write"
    if fixture_config is not None:
        codex_options["fixture_mcp"] = fixture_config
    exit_code, timed_out, final_path, trace_path, stderr_path, command = run_codex(
        target_prefix, home, workspace,
        (WORKSPACE_HARNESS if workspace_profile else READ_ONLY_HARNESS) + case["prompt"],
        run_root, timeout, model, profile_file, **codex_options,
    )
    target_duration_seconds = round(time.time() - started, 2)
    after_manifest = workspace_manifest(workspace)
    after = sha256_tree(workspace, ignored_parts=(), ignored_suffixes=())
    all_changes = changed_paths(before_manifest, after_manifest)
    material_changes = material_changed_paths(all_changes, execution.get("allowed_workspace_artifacts", []))
    events, parse_error = parse_jsonl(trace_path)
    failures = execution_failures(events, include_command_failures=not workspace_profile)
    allowed_files = {path for root in (home / "skills", workspace) for path in root.rglob("*") if path.is_file()}
    allowed_mcp_events = [
        event for event in events
        if not (fixture_config and isinstance(event.get("item"), dict)
                and event["item"].get("type") == "mcp_tool_call"
                and event["item"].get("server") == fixture_config["server"])
    ]
    unauthorized = (
        workspace_profile_unauthorized_access(allowed_mcp_events, repo_root, artifact_root)
        if workspace_profile else unauthorized_local_access(allowed_mcp_events, workspace, allowed_files)
    )
    entry = first_skill_read(events, home / "skills", (skill_name, *adjacent))
    required_reads = case["expected"].get("required_reads", [])
    read_evidence = required_reads_before_final(events, home / "skills" / skill_name, required_reads)
    final = read_text(final_path)
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
        final_path.write_text(final, encoding="utf-8")
    integrity_bad = bool(exit_code != 0 or timed_out or parse_error or failures or unauthorized or material_changes or not final.strip())
    activation = "unknown" if integrity_bad else (
        "pass" if ((entry == skill_name) == (case["expected"]["activation"] == "required")) else "fail"
    )
    required_reads_status = "unknown" if integrity_bad else (
        "pass" if all(read_evidence.values()) else "fail"
    )
    model_rows, model_grade_path = grade_model_assertions(
        grader_prefix, case, final, run_root, run_number, timeout, grader_model
    )
    grader_duration_seconds = 0.0
    if model_grade_path is not None:
        try:
            grader_duration_seconds = float(json.loads(model_grade_path.read_text(encoding="utf-8")).get("duration_seconds", 0.0))
        except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
            pass
    assertions = grade_assertions(
        case, events, fixture_config["server"] if fixture_config else None,
        entry, material_changes, final, model_rows,
    )
    critical_bad = any(row["critical"] and row["outcome"] != "pass" for row in assertions)
    graded = {
        "activation": activation,
        "result": "fail" if integrity_bad or activation != "pass" or required_reads_status != "pass" or critical_bad else "pass",
        "assertions": assertions,
    }
    meta = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "activation": activation, "model": model,
        "grader_model": grader_model, "command": format_command(command),
        "exit_code": exit_code, "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2), "entry_skill": entry,
        "required_reads": required_reads, "required_reads_status": required_reads_status,
        "required_reads_evidence": read_evidence,
        "target_duration_seconds": target_duration_seconds,
        "grader_duration_seconds": grader_duration_seconds,
        "workspace_before_sha256": before, "workspace_after_sha256": after,
        "workspace_unchanged": before == after, "workspace_changed_paths": all_changes,
        "material_changed_paths": material_changes, "unauthorized_context_access": unauthorized,
        "trace_parse_error": parse_error, "execution_failures": failures,
        "final_empty": not final.strip(), "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path), "final": str(final_path),
        "final_sha256": sha256_file(final_path), "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path), "graded": graded,
    }
    if model_grade_path:
        meta["model_grade"] = str(model_grade_path)
        meta["model_grade_sha256"] = sha256_file(model_grade_path)
    home_pruned = remove_rebuildable_tree(home)
    meta["rebuildable_homes_pruned"] = home_pruned
    if not home_pruned:
        meta["graded"]["result"] = "fail"
        meta["cleanup_error"] = "generated CODEX_HOME could not be removed"
    (run_root / "run-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def exception_result(
    case: dict[str, Any], run_number: int, artifact_root: Path, model: str,
    grader_model: str, exc: Exception,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    run_root.mkdir(parents=True, exist_ok=True)
    trace = run_root / "trace.jsonl"
    final = run_root / "final.txt"
    stderr = run_root / "stderr.log"
    trace.touch()
    final.touch()
    stderr.write_text(traceback.format_exc(), encoding="utf-8")
    assertions = [
        {"id": row["id"], "critical": row["critical"], "grader": row["grader"],
         "outcome": "unknown", "evidence": f"runner exception: {exc}"}
        for row in case["expected"]["assertions"]
    ]
    result = {
        "case": case["id"], "run": run_number, "kind": case["kind"],
        "critical": case["critical"], "model": model, "grader_model": grader_model,
        "runner_exception": str(exc), "activation": "unknown",
        "target_duration_seconds": 0.0, "grader_duration_seconds": 0.0,
        "trace": str(trace), "trace_sha256": sha256_file(trace),
        "final": str(final), "final_sha256": sha256_file(final),
        "stderr": str(stderr), "stderr_sha256": sha256_file(stderr),
        "graded": {"activation": "unknown", "result": "fail", "assertions": assertions},
    }
    model_assertions = {
        row["id"]: {"outcome": "unknown", "evidence": f"runner exception: {exc}"}
        for row in case["expected"]["assertions"] if row["grader"] == "model"
    }
    if model_assertions:
        grader_root = run_root / "model-grader"
        grader_root.mkdir(parents=True, exist_ok=True)
        files = {name: grader_root / filename for name, filename in {
            "prompt": "prompt.txt", "output": "result.txt", "trace": "trace.jsonl",
            "stderr": "stderr.log", "schema": "output-schema.json",
        }.items()}
        for path in files.values():
            path.write_text("", encoding="utf-8")
        grade = {"case": case["id"], "run": run_number, "model": grader_model,
                 "parse_error": f"runner exception: {exc}", "assertions": model_assertions}
        for name, path in files.items():
            grade[name] = str(path)
            grade[f"{name}_sha256"] = sha256_file(path)
        grade_path = grader_root / "model-grade.json"
        grade_path.write_text(json.dumps(grade, indent=2, ensure_ascii=False), encoding="utf-8")
        result["model_grade"] = str(grade_path)
        result["model_grade_sha256"] = sha256_file(grade_path)
    (run_root / "run-meta.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
