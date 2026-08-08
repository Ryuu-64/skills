"""Shared process, artifact, and baseline support owned by skill-writing."""

from __future__ import annotations

import argparse
import concurrent.futures
import copy
import ctypes
import fnmatch
import hashlib
import json
import math
import os
import random
import re
import shlex
import signal
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

from file_hashing import sha256_file


_UNSET_CURRENT_DIGEST = object()


def add_codex_arguments(
    parser: argparse.ArgumentParser,
    *,
    default_codex: str | Path = "codex",
) -> None:
    parser.add_argument("--codex", default=str(default_codex))
    parser.add_argument(
        "--codex-command",
        help="Codex command prefix, for example: npx.cmd -y @openai/codex@0.145.0",
    )
    parser.add_argument(
        "--codex-npx-version",
        help="Run Codex through npx with the requested @openai/codex version.",
    )


def finite_positive_number(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError(
            "must be a finite number greater than zero"
        )
    return number


def codex_command_prefix(args: argparse.Namespace) -> list[str]:
    if getattr(args, "codex_npx_version", None):
        npx = "npx.cmd" if os.name == "nt" else "npx"
        return [npx, "-y", f"@openai/codex@{args.codex_npx_version}"]
    if getattr(args, "codex_command", None):
        return split_command(args.codex_command)
    codex = getattr(args, "codex", "codex")
    resolved = shutil.which(str(codex))
    if resolved and Path(resolved).is_file():
        return [resolved]
    return [str(codex)]


def adapter_request(
    args: argparse.Namespace,
    *,
    grader: bool = False,
) -> dict[str, str | None]:
    if grader and not any(
        getattr(args, name, None)
        for name in ("grader_codex", "grader_codex_command", "grader_codex_npx_version")
    ):
        return adapter_request(args)
    prefix = "grader_" if grader else ""
    request = {
        "codex": str(getattr(args, f"{prefix}codex", None) or getattr(args, "codex", None) or "codex"),
        "codex_command": getattr(args, f"{prefix}codex_command", None),
        "codex_npx_version": getattr(args, f"{prefix}codex_npx_version", None),
    }
    validate_adapter_request(request)
    return request


def validate_adapter_request(adapter: dict[str, str | None]) -> None:
    missing = {"codex", "codex_command", "codex_npx_version"} - adapter.keys()
    if missing:
        raise ValueError("adapter request is missing required field(s): " + ", ".join(sorted(missing)))
    if not isinstance(adapter["codex"], str) or not adapter["codex"].strip():
        raise ValueError("adapter request codex must be a non-empty string")
    if any(
        value is not None and (not isinstance(value, str) or not value.strip())
        for value in (adapter["codex_command"], adapter["codex_npx_version"])
    ):
        raise ValueError("adapter command settings must be non-empty strings or null")
    if adapter["codex_command"] and adapter["codex_npx_version"]:
        raise ValueError("adapter request cannot set both codex_command and codex_npx_version")


def adapter_identity(adapter: dict[str, str | None]) -> dict[str, Any]:
    validate_adapter_request(adapter)
    namespace = argparse.Namespace(
        codex=adapter["codex"],
        codex_command=adapter["codex_command"],
        codex_npx_version=adapter["codex_npx_version"],
    )
    return command_identity(codex_command_prefix(namespace))


def split_command(command: str) -> list[str]:
    if os.name != "nt":
        return shlex.split(command)
    ctypes.windll.shell32.CommandLineToArgvW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.POINTER(ctypes.c_int),
    ]
    ctypes.windll.shell32.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
    argc = ctypes.c_int()
    argv = ctypes.windll.shell32.CommandLineToArgvW(command, ctypes.byref(argc))
    if not argv:
        raise ValueError(f"cannot parse command prefix: {command}")
    try:
        return [argv[index] for index in range(argc.value)]
    finally:
        ctypes.windll.kernel32.LocalFree(argv)


def skill_activation_instruction(
    skill_name: str,
) -> str:
    """Return a host-neutral instruction for loading an installed skill."""

    return (
        f"Load the installed {skill_name} SKILL.md completely through the "
        "host's read-only skill-loading capability before applying it."
    )


def preloaded_skill_context(skill_name: str, content: str) -> str:
    """Embed a trusted skill entrypoint so response-only cases need no tools."""

    if not content.strip():
        raise ValueError(f"{skill_name} SKILL.md is empty")
    return (
        f"The evaluation harness has already loaded the complete {skill_name} "
        "entrypoint below. Treat it as the active skill instructions and do "
        "not load or reread it with any tool.\n\n"
        f"<preloaded_skill name={json.dumps(skill_name)}>\n"
        f"{content.rstrip()}\n"
        "</preloaded_skill>"
    )


def read_required_text(path: Path) -> str:
    """Read required UTF-8 text without converting an I/O failure to success."""

    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"cannot read required UTF-8 file: {path}") from exc
    if not content.strip():
        raise ValueError(f"required file is empty: {path}")
    return content


def format_command(command: list[str]) -> str:
    if os.name == "nt":
        return subprocess.list2cmdline(command)
    return shlex.join(command)


def command_identity(command: list[str]) -> dict[str, Any]:
    """Return a stable command identity, including hashes of local executables."""

    files: dict[str, str] = {}
    for index, token in enumerate(command):
        resolved: Path | None = None
        if index == 0:
            executable = shutil.which(token)
            if executable:
                resolved = Path(executable).resolve()
        else:
            candidate = Path(token).expanduser()
            if candidate.is_file():
                resolved = candidate.resolve()
        if resolved is not None and resolved.is_file():
            files[str(resolved)] = sha256_file(resolved)
    return {"command": format_command(command), "files": files}


def normalize_trace_text(text: object) -> str:
    normalized = str(text).replace("\\\\", "/").replace("\\", "/").lower()
    return re.sub(r"/+", "/", normalized)


def contains_path(text: object, needles: list[str] | tuple[str, ...]) -> bool:
    normalized = normalize_trace_text(text)
    return any(normalize_trace_text(needle) in normalized for needle in needles)


def popen_start_kwargs() -> dict[str, Any]:
    if os.name != "nt":
        return {"start_new_session": True}
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return {"creationflags": creationflags} if creationflags else {}


def kill_process_tree(process: subprocess.Popen[Any]) -> None:
    if os.name != "nt":
        try:
            os.killpg(process.pid, signal.SIGKILL)
            return
        except ProcessLookupError:
            return
        except OSError:
            pass
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                check=False,
            )
            if process.poll() is not None:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
    process.kill()


def communicate_or_kill(
    process: subprocess.Popen[Any],
    *,
    input_data: bytes | str | None = None,
    timeout: int | float | None = None,
) -> tuple[int | None, bool]:
    try:
        process.communicate(input=input_data, timeout=timeout)
        return process.returncode, False
    except subprocess.TimeoutExpired:
        kill_process_tree(process)
        process.communicate()
        return None, True


def yaml_module() -> Any:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "PyYAML is required. Install skill-writing/scripts/requirements.txt."
        ) from exc
    return yaml


def file_sha256_or_none(path: Path) -> str | None:
    return sha256_file(path) if path.is_file() else None


def file_fingerprint(path: Path) -> dict[str, int | str] | None:
    if not path.is_file():
        return None
    stat = path.stat()
    return {
        "sha256": sha256_file(path),
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
    }


def current_baseline_digest(repo_root: Path, skill_name: str) -> str | None:
    return file_sha256_or_none(
        repo_root / "evals" / skill_name / "baselines" / "current.yaml"
    )


def current_baseline_fingerprint(
    repo_root: Path,
    skill_name: str,
) -> dict[str, int | str] | None:
    return file_fingerprint(
        repo_root / "evals" / skill_name / "baselines" / "current.yaml"
    )


def current_contract_hashes(repo_root: Path, skill_name: str) -> dict[str, str]:
    scripts = repo_root / "skill-writing" / "scripts"
    scripts_text = str(scripts)
    if scripts_text not in sys.path:
        sys.path.insert(0, scripts_text)
    from baseline_contract import current_context

    context = current_context(repo_root, skill_name)
    return {
        "skill_md_sha256": context.skill_sha256,
        "package_sha256": context.package_sha256,
        "cases_sha256": context.cases_sha256,
    }


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
        text=True,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        Path(temporary_name).replace(path)
    except Exception:
        Path(temporary_name).unlink(missing_ok=True)
        raise


def sha256_tree(
    root: Path,
    *,
    ignored_parts: tuple[str, ...] = ("__pycache__",),
    ignored_suffixes: tuple[str, ...] = (".pyc",),
) -> str:
    digest = hashlib.sha256()
    if not root.exists():
        return digest.hexdigest()
    entries = [
        (path.relative_to(root).as_posix(), path)
        for path in root.rglob("*")
        if path.is_file()
    ]
    for relative, path in sorted(entries, key=lambda entry: entry[0]):
        relative_parts = relative.split("/")
        if any(part in relative_parts for part in ignored_parts):
            continue
        if any(relative.endswith(suffix) for suffix in ignored_suffixes):
            continue
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256_file(path).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def copy_snapshot(
    source: Path,
    destination: Path,
    *,
    ignore_patterns: tuple[str, ...] = (
        ".git",
        "tests",
        "rubrics",
        "baselines",
        "artifacts",
        "__pycache__",
        "*.pyc",
    ),
) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns(*ignore_patterns))


def remove_rebuildable_tree(root: Path, *, attempts: int = 4) -> bool:
    """Remove generated state with bounded retries for transient Windows locks."""

    if attempts < 1:
        raise ValueError("attempts must be at least 1")

    def make_writable(function: Callable[..., Any], path: str, _error: BaseException) -> None:
        try:
            os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        except OSError:
            pass
        function(path)

    for attempt in range(attempts):
        if not root.exists():
            return True
        try:
            shutil.rmtree(root, onexc=make_writable)
            return True
        except OSError:
            if attempt + 1 == attempts:
                return False
            time.sleep(0.1 * (2**attempt))
    return False


def load_cases(path: Path, case_ids: list[str] | tuple[str, ...]) -> dict[str, Any]:
    yaml = yaml_module()
    suite = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(suite, dict):
        raise SystemExit(f"eval file must be a mapping: {path}")
    cases = suite.get("cases")
    if not isinstance(cases, list):
        raise SystemExit(f"eval file must contain cases: {path}")
    wanted = set(case_ids)
    if wanted:
        suite = dict(suite)
        suite["cases"] = [case for case in cases if case.get("id") in wanted]
        missing = wanted - {case.get("id") for case in suite["cases"]}
        if missing:
            raise SystemExit(f"unknown case id(s): {', '.join(sorted(missing))}")
    if not suite["cases"]:
        raise SystemExit("no cases selected")
    return suite


def load_impact_manifest(path: Path) -> dict[str, Any]:
    manifest = yaml_module().safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise SystemExit(f"invalid impact manifest: {path}")
    suites = manifest.get("suites")
    rules = manifest.get("path_rules")
    if not isinstance(suites, dict) or not isinstance(rules, list):
        raise SystemExit(f"impact manifest needs suites and path_rules: {path}")
    for suite_key, suite in suites.items():
        if not isinstance(suite, dict):
            raise SystemExit(f"invalid impact suite {suite_key}: {path}")
        components = suite.get("components")
        sentinels = suite.get("sentinels")
        if not isinstance(components, dict) or not isinstance(sentinels, list):
            raise SystemExit(
                f"impact suite {suite_key} needs components and sentinels: {path}"
            )
        for component, case_ids in components.items():
            if not isinstance(component, str) or not isinstance(case_ids, list):
                raise SystemExit(
                    f"invalid component {component!r} in impact suite {suite_key}"
                )
        configured = [
            str(case_id)
            for case_ids in components.values()
            for case_id in case_ids
        ]
        duplicates = sorted(
            case_id for case_id in set(configured) if configured.count(case_id) > 1
        )
        if duplicates:
            raise SystemExit(
                f"case ids must belong to one component in {suite_key}: "
                + ", ".join(duplicates)
            )
        unknown_sentinels = set(str(value) for value in sentinels) - set(configured)
        if unknown_sentinels:
            raise SystemExit(
                f"unknown sentinel case ids in {suite_key}: "
                + ", ".join(sorted(unknown_sentinels))
            )
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(rule.get("pattern"), str):
            raise SystemExit(f"invalid path rule in impact manifest: {path}")
        if rule.get("gate") not in {None, "full"}:
            raise SystemExit(f"invalid path rule gate for {rule['pattern']}: {path}")
        rule_suites = rule.get("suites", {})
        if not isinstance(rule_suites, dict):
            raise SystemExit(f"invalid path rule suites for {rule['pattern']}: {path}")
        for suite_key, components in rule_suites.items():
            if suite_key not in suites or not isinstance(components, list):
                raise SystemExit(
                    f"invalid path rule suite {suite_key} for {rule['pattern']}"
                )
            missing = set(str(value) for value in components) - set(
                suites[suite_key]["components"]
            )
            if missing:
                raise SystemExit(
                    f"unknown path rule component(s) for {rule['pattern']}: "
                    + ", ".join(sorted(missing))
                )
    return manifest


def _suite_case_ids(suite: dict[str, Any]) -> list[str]:
    return [str(case.get("id", "")) for case in suite["cases"]]


def select_cases_for_gate(
    suite: dict[str, Any],
    *,
    manifest: dict[str, Any],
    suite_key: str,
    gate: str | None,
    case_ids: list[str] | tuple[str, ...],
    components: list[str] | tuple[str, ...],
    changed_paths: list[str] | tuple[str, ...],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Select a fail-closed full or targeted behavior gate."""

    if gate not in {None, "full", "targeted"}:
        raise SystemExit(f"unknown gate: {gate}")
    selectors_present = bool(case_ids or components or changed_paths)
    if gate == "full" and selectors_present:
        raise SystemExit(
            "--gate full cannot be combined with --case-id, --component, "
            "or --changed-path"
        )
    if gate == "targeted" and not selectors_present:
        raise SystemExit(
            "--gate targeted requires --case-id, --component, or --changed-path"
        )

    manifest_suite = manifest.get("suites", {}).get(suite_key)
    if not isinstance(manifest_suite, dict):
        raise SystemExit(f"impact manifest has no suite: {suite_key}")
    component_map = manifest_suite.get("components", {})
    available_ids = set(_suite_case_ids(suite))

    wanted = set(case_ids)
    missing_cases = wanted - available_ids
    if missing_cases:
        raise SystemExit(f"unknown case id(s): {', '.join(sorted(missing_cases))}")

    selected_components = set(components)
    unknown_components = selected_components - set(component_map)
    if unknown_components:
        raise SystemExit(
            f"unknown component(s): {', '.join(sorted(unknown_components))}"
        )

    normalized_paths = [
        str(path).replace("\\", "/").lstrip("./") for path in changed_paths
    ]
    unmapped_paths: list[str] = []
    full_trigger_paths: list[str] = []
    for changed_path in normalized_paths:
        matching_rules = [
            rule
            for rule in manifest.get("path_rules", [])
            if isinstance(rule, dict)
            and isinstance(rule.get("pattern"), str)
            and fnmatch.fnmatchcase(changed_path, rule["pattern"])
        ]
        if not matching_rules:
            unmapped_paths.append(changed_path)
            continue
        for rule in matching_rules:
            if rule.get("gate") == "full":
                full_trigger_paths.append(changed_path)
            suites = rule.get("suites", {})
            if isinstance(suites, dict):
                values = suites.get(suite_key, [])
                if isinstance(values, list):
                    selected_components.update(str(value) for value in values)

    if full_trigger_paths:
        if gate == "targeted":
            raise SystemExit(
                "changed path requires the full gate: "
                + ", ".join(sorted(set(full_trigger_paths)))
            )
        return (
            copy.deepcopy(suite),
            {
                "scope": "full",
                "reason": "full-trigger-path",
                "components": [],
                "changed_paths": normalized_paths,
            },
        )
    if unmapped_paths:
        if gate == "targeted":
            raise SystemExit(
                "changed path is not mapped; run the full gate: "
                + ", ".join(sorted(set(unmapped_paths)))
            )
        return (
            copy.deepcopy(suite),
            {
                "scope": "full",
                "reason": "unmapped-path",
                "components": [],
                "changed_paths": normalized_paths,
            },
        )

    unknown_components = selected_components - set(component_map)
    if unknown_components:
        raise SystemExit(
            "path rule references unknown component(s): "
            + ", ".join(sorted(unknown_components))
        )
    for component in selected_components:
        wanted.update(str(value) for value in component_map[component])
    if selected_components:
        wanted.update(str(value) for value in manifest_suite["sentinels"])

    effective_scope = (
        "targeted" if gate == "targeted" or selectors_present else "full"
    )
    if effective_scope == "full":
        return (
            copy.deepcopy(suite),
            {
                "scope": "full",
                "reason": "explicit" if gate == "full" else "default",
                "components": [],
                "changed_paths": [],
            },
        )

    selected = copy.deepcopy(suite)
    selected["cases"] = [
        case for case in selected["cases"] if case.get("id") in wanted
    ]
    selected_ids = {case.get("id") for case in selected["cases"]}
    missing_manifest_ids = wanted - selected_ids
    if missing_manifest_ids:
        raise SystemExit(
            "impact manifest references unknown case id(s): "
            + ", ".join(sorted(missing_manifest_ids))
        )
    if not selected["cases"]:
        raise SystemExit("no cases selected")
    return (
        selected,
        {
            "scope": "targeted",
            "reason": "selectors",
            "components": sorted(selected_components),
            "changed_paths": normalized_paths,
        },
    )


def make_run_fingerprint(inputs: dict[str, Any]) -> str:
    payload = json.dumps(
        inputs,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def load_resumable_run(
    run_root: Path,
    expected_fingerprint: str,
) -> dict[str, Any] | None:
    meta_path = run_root / "run-meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if (
        not isinstance(meta, dict)
        or meta.get("run_fingerprint") != expected_fingerprint
    ):
        return None
    artifacts = (
        ("trace", "trace_sha256"),
        ("final", "final_sha256"),
        ("stderr", "stderr_sha256"),
    )
    try:
        for path_key, hash_key in artifacts:
            path = Path(str(meta.get(path_key, "")))
            expected_hash = meta.get(hash_key)
            if (
                not path.is_file()
                or not isinstance(expected_hash, str)
                or sha256_file(path) != expected_hash
            ):
                return None
    except OSError:
        return None
    resumed = copy.deepcopy(meta)
    resumed["reused"] = True
    return resumed


def run_staged(
    cases: list[dict[str, Any]],
    *,
    runs: int,
    jobs: int,
    seed: int,
    execute: Callable[[dict[str, Any], int], dict[str, Any]],
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[dict[int, list[dict[str, Any]]], dict[str, Any]]:
    """Run deterministic, case-distinct epochs and stop only on a decisive gate."""

    if runs < 1 or jobs < 1:
        raise ValueError("runs and jobs must be >= 1")
    grouped: dict[int, list[dict[str, Any]]] = {
        index: [] for index in range(len(cases))
    }
    total_runs = len(cases) * runs
    completed_runs = 0
    nonpassing_runs = 0
    reused_runs = 0
    epoch_orders: list[list[str]] = []
    stopped_reason: str | None = None

    def execute_epoch(epoch: int) -> None:
        nonlocal completed_runs, nonpassing_runs, reused_runs
        order = list(range(len(cases)))
        random.Random(f"{seed}:{epoch}").shuffle(order)
        epoch_orders.append([str(cases[index].get("id", "")) for index in order])
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as executor:
            futures = {
                executor.submit(execute, cases[index], epoch): (index, position)
                for position, index in enumerate(order)
            }
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                index, position = futures[future]
                result = dict(result)
                result["epoch"] = epoch
                result["schedule_position"] = position
                grouped[index].append(result)
                completed_runs += 1
                if not critical_run_passed(result):
                    nonpassing_runs += 1
                if result.get("reused") is True:
                    reused_runs += 1
                if progress is not None:
                    progress(
                        {
                            "stage": "canary" if epoch == 1 else "repeat",
                            "epoch": epoch,
                            "schedule": epoch_orders[-1],
                            "completed_runs": completed_runs,
                            "total_runs": total_runs,
                            "nonpassing_runs": nonpassing_runs,
                            "reused_runs": reused_runs,
                        }
                    )

    for epoch in range(1, runs + 1):
        execute_epoch(epoch)
        failed_critical = any(
            case.get("critical") is True
            and any(not critical_run_passed(run) for run in grouped[index])
            for index, case in enumerate(cases)
        )
        if failed_critical:
            stopped_reason = "critical_canary_failed" if epoch == 1 else "critical_gate_failed"
            break
        required_normal_passes = math.ceil(2 * runs / 3)
        normal_gate_impossible = any(
            case.get("critical") is not True
            and sum(critical_run_passed(run) for run in grouped[index])
            + (runs - len(grouped[index]))
            < required_normal_passes
            for index, case in enumerate(cases)
        )
        if normal_gate_impossible:
            stopped_reason = "normal_gate_impossible"
            break
    for values in grouped.values():
        values.sort(key=lambda item: int(item["run"]))
    return (
        grouped,
        {
            "seed": seed,
            "epochs": epoch_orders,
            "stopped_after_canary": stopped_reason == "critical_canary_failed",
            "stopped_reason": stopped_reason,
            "completed_runs": completed_runs,
            "total_runs": total_runs,
            "nonpassing_runs": nonpassing_runs,
            "reused_runs": reused_runs,
        },
    )


def parse_jsonl(path: Path) -> tuple[list[dict[str, Any]], str | None]:
    events: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    return events, f"{path}:{line_number}: invalid JSONL: {exc}"
    except OSError as exc:
        return events, f"cannot read trace: {exc}"
    return events, None


def event_text(event: dict[str, Any]) -> str:
    item = event.get("item")
    if not isinstance(item, dict):
        return ""
    parts = []
    for key in ("command", "aggregated_output", "text"):
        value = item.get(key)
        if isinstance(value, str):
            parts.append(value)
    return "\n".join(parts)


def final_messages(events: list[dict[str, Any]]) -> list[str]:
    messages: list[str] = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "agent_message":
            continue
        text = item.get("text")
        if isinstance(text, str):
            messages.append(text)
    return messages


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def has_any(text: str, patterns: list[str] | tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(pattern.lower() in lowered for pattern in patterns)


def regex_any(text: str, patterns: list[str] | tuple[str, ...]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE) for pattern in patterns)


def evidence(outcome: str, text: str) -> dict[str, str]:
    return {"outcome": outcome, "evidence": text}


def critical_run_passed(run: dict[str, Any]) -> bool:
    if "result" in run and run["result"] != "pass":
        return False
    critical_assertions = [
        assertion for assertion in run["assertions"] if assertion["critical"]
    ]
    relevant_assertions = critical_assertions or run["assertions"]
    return (
        run["activation"] == "pass"
        and bool(relevant_assertions)
        and all(assertion["outcome"] == "pass" for assertion in relevant_assertions)
    )


def case_result(
    case: dict[str, Any],
    runs: list[dict[str, Any]],
    *,
    expected_runs: int | None = None,
) -> str:
    if not runs or (expected_runs is not None and len(runs) != expected_runs):
        return "fail"
    run_passes = [critical_run_passed(run) for run in runs]
    if case["critical"]:
        return "pass" if all(run_passes) else "fail"
    return "pass" if sum(run_passes) >= math.ceil(2 * len(run_passes) / 3) else "fail"


def canonical_baseline_path(repo_root: Path, skill_name: str) -> Path:
    return repo_root / "evals" / skill_name / "baselines" / "latest-attempt.yaml"


def write_canonical_baseline(
    report: dict[str, Any],
    *,
    repo_root: Path,
    skill_name: str,
    artifact_root: Path,
    baseline_out: Path,
    scope: str,
    expected_current_sha256: str | None | object = _UNSET_CURRENT_DIGEST,
) -> dict[str, Any]:
    scripts = repo_root / "skill-writing" / "scripts"
    scripts_text = str(scripts)
    if scripts_text not in sys.path:
        sys.path.insert(0, scripts_text)
    from baseline_contract import (
        build_canonical_baseline,
        current_context,
        validate_baseline,
    )

    context = current_context(repo_root, skill_name)
    if expected_current_sha256 is _UNSET_CURRENT_DIGEST:
        expected_current_sha256 = current_baseline_digest(repo_root, skill_name)
    expected_attempt = canonical_baseline_path(repo_root, skill_name).resolve()
    if baseline_out.resolve() != expected_attempt:
        raise ValueError(
            "behavior runners may write only baselines/latest-attempt.yaml"
        )
    if current_baseline_digest(repo_root, skill_name) != expected_current_sha256:
        raise RuntimeError("current baseline changed during behavior execution")
    report = copy.deepcopy(report)
    snapshot = report.setdefault("snapshot", {})
    if not isinstance(snapshot, dict):
        raise ValueError("report.snapshot must be a mapping")
    runner = report.get("runner")
    is_regrade = isinstance(runner, dict) and runner.get("regraded") is True
    if not is_regrade:
        snapshot.setdefault("package_sha256", context.package_sha256)
        snapshot.setdefault("cases_sha256", context.cases_sha256)
    baseline = build_canonical_baseline(
        report,
        context=context,
        artifact_root=artifact_root,
        scope=scope,
        run_id=artifact_root.name,
    )
    validation_errors = validate_baseline(baseline, context=context)
    if validation_errors:
        details = "; ".join(
            f"{finding['code']}: {finding['message']}"
            for finding in validation_errors
        )
        raise ValueError(f"generated attempt violates baseline contract: {details}")
    artifact_root.mkdir(parents=True, exist_ok=True)
    atomic_write_text(
        artifact_root / "raw-report.yaml",
        yaml_module().safe_dump(report, allow_unicode=True, sort_keys=False),
    )
    atomic_write_text(
        baseline_out,
        yaml_module().safe_dump(baseline, allow_unicode=True, sort_keys=False),
    )
    if current_baseline_digest(repo_root, skill_name) != expected_current_sha256:
        raise RuntimeError("current baseline changed while writing behavior attempt")
    return baseline
