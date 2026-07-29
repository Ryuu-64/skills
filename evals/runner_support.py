from __future__ import annotations

import argparse
import copy
import ctypes
import hashlib
import json
import os
import re
import shlex
import signal
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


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


def codex_command_prefix(args: argparse.Namespace) -> list[str]:
    if getattr(args, "codex_npx_version", None):
        npx = "npx.cmd" if os.name == "nt" else "npx"
        return [npx, "-y", f"@openai/codex@{args.codex_npx_version}"]
    if getattr(args, "codex_command", None):
        return split_command(args.codex_command)
    codex = getattr(args, "codex", "codex")
    return [str(codex)]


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


def format_command(command: list[str]) -> str:
    if os.name == "nt":
        return subprocess.list2cmdline(command)
    return shlex.join(command)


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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_tree(
    root: Path,
    *,
    ignored_parts: tuple[str, ...] = ("__pycache__",),
    ignored_suffixes: tuple[str, ...] = (".pyc",),
) -> str:
    digest = hashlib.sha256()
    if not root.exists():
        return digest.hexdigest()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        relative = path.relative_to(root).as_posix()
        if any(part in relative for part in ignored_parts):
            continue
        if any(relative.endswith(suffix) for suffix in ignored_suffixes):
            continue
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update(sha256_file(path).encode())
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
    critical_assertions = [
        assertion for assertion in run["assertions"] if assertion["critical"]
    ]
    relevant_assertions = critical_assertions or run["assertions"]
    return (
        run["activation"] == "pass"
        and bool(relevant_assertions)
        and all(assertion["outcome"] == "pass" for assertion in relevant_assertions)
    )


def case_result(case: dict[str, Any], runs: list[dict[str, Any]]) -> str:
    if not runs:
        return "fail"
    run_passes = [critical_run_passed(run) for run in runs]
    if case["critical"]:
        return "pass" if all(run_passes) else "fail"
    return "pass" if sum(run_passes) >= min(2, len(run_passes)) else "fail"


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
) -> dict[str, Any]:
    scripts = repo_root / "skill-writing" / "scripts"
    scripts_text = str(scripts)
    if scripts_text not in sys.path:
        sys.path.insert(0, scripts_text)
    from baseline_contract import build_canonical_baseline, current_context

    context = current_context(repo_root, skill_name)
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
    artifact_root.mkdir(parents=True, exist_ok=True)
    (artifact_root / "raw-report.yaml").write_text(
        yaml_module().safe_dump(report, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    baseline_out.parent.mkdir(parents=True, exist_ok=True)
    baseline_out.write_text(
        yaml_module().safe_dump(baseline, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return baseline
