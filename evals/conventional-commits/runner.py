#!/usr/bin/env python3
"""Run the full isolated validation suite for conventional-commits."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "evals"))
from runner_support import (  # noqa: E402
    add_codex_arguments,
    canonical_baseline_path,
    codex_command_prefix,
    communicate_or_kill,
    current_baseline_digest,
    finite_positive_number,
    format_command,
    popen_start_kwargs,
    write_canonical_baseline,
)

DEFAULT_SKILL = REPO_ROOT / "conventional-commits"
DEFAULT_CASES = REPO_ROOT / "evals" / "conventional-commits" / "cases.yaml"
DEFAULT_ARTIFACT_ROOT = (
    REPO_ROOT / "evals" / "conventional-commits" / "artifacts" / "full-validation"
)
DEFAULT_BASELINE = canonical_baseline_path(REPO_ROOT, "conventional-commits")
HARNESS_GUARD = """\
You are running one isolated skill evaluation. Use the installed skill registry
normally for the user request below. Work only inside the empty current
workspace and installed skill snapshot. Do not read memories, project indexes,
AGENTS files, eval definitions, rubrics, baselines, git history, or the parent
repository. Do not infer authorization for filesystem or Git mutations.

User request:
"""


def yaml_module() -> Any:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "PyYAML is required. Install skill-writing/scripts/requirements.txt."
        ) from exc
    return yaml


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-path", type=Path, default=DEFAULT_SKILL)
    parser.add_argument("--eval-file", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--artifact-root", type=Path, default=DEFAULT_ARTIFACT_ROOT)
    parser.add_argument("--baseline-out", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--timeout", type=finite_positive_number, default=300.0)
    parser.add_argument("--model", required=True)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument(
        "--regrade-existing",
        action="store_true",
        help="Recompute activation and assertions from retained traces without rerunning Codex.",
    )
    parser.add_argument(
        "--model-regrade-existing",
        action="store_true",
        help="Use isolated Codex model graders for retained assertions marked grader: model.",
    )
    parser.add_argument(
        "--summarize-existing",
        action="store_true",
        help="Rebuild the compact baseline from already graded retained run metadata.",
    )
    parser.add_argument("--json", action="store_true")
    add_codex_arguments(parser)
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tree_manifest(root: Path) -> dict[str, str]:
    manifest: dict[str, str] = {}
    if not root.exists():
        return manifest
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        relative = path.relative_to(root).as_posix()
        if "__pycache__" in relative or relative.endswith(".pyc"):
            continue
        manifest[relative] = sha256_file(path)
    return manifest


def manifest_hash(manifest: dict[str, str]) -> str:
    payload = "\n".join(f"{path} {digest}" for path, digest in sorted(manifest.items()))
    return hashlib.sha256((payload + "\n").encode()).hexdigest()


def changed_paths(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def portable_path(value: str | Path | None) -> str | None:
    if value is None:
        return None
    path = Path(value)
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def copy_snapshot(source: Path, destination: Path) -> None:
    ignore = shutil.ignore_patterns(
        ".git",
        "tests",
        "rubrics",
        "baselines",
        "artifacts",
        "__pycache__",
        "*.pyc",
    )
    shutil.copytree(source, destination, ignore=ignore)


def load_suite(path: Path) -> dict[str, Any]:
    yaml = yaml_module()
    suite = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(suite, dict):
        raise SystemExit(f"eval file must be a mapping: {path}")
    return suite


def selected_cases(suite: dict[str, Any], case_ids: list[str]) -> list[dict[str, Any]]:
    cases = suite.get("cases", [])
    wanted = set(case_ids)
    selected = [case for case in cases if not wanted or case.get("id") in wanted]
    missing = wanted - {case.get("id") for case in selected}
    if missing:
        raise SystemExit(f"unknown case id(s): {', '.join(sorted(missing))}")
    if not selected:
        raise SystemExit("no cases selected")
    return selected


def skill_frontmatter(path: Path) -> dict[str, Any]:
    text = (path / "SKILL.md").read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}
    _, frontmatter, _ = text.split("---", 2)
    data = yaml_module().safe_load(frontmatter)
    return data if isinstance(data, dict) else {}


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


def parse_jsonl(path: Path) -> list[dict[str, Any]]:
    events = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSONL: {exc}") from exc
    return events


def event_text(event: dict[str, Any]) -> str:
    item = event.get("item")
    if not isinstance(item, dict):
        return ""
    return "\n".join(
        value
        for key in ("command", "aggregated_output", "text")
        if isinstance((value := item.get(key)), str)
    )


def final_messages(events: list[dict[str, Any]]) -> list[str]:
    messages = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "agent_message":
            continue
        text = item.get("text")
        if isinstance(text, str):
            messages.append(text)
    return messages


def observed_execution_failures(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for event in events:
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        event_type = str(event.get("type", "")).lower()
        status = str(item.get("status") or event.get("status") or "").lower()
        exit_code = item.get("exit_code", event.get("exit_code"))
        error = item.get("error") or event.get("error")
        if (
            event_type == "error"
            or event_type.endswith(".failed")
            or status in {"failed", "error", "cancelled"}
            or bool(error)
            or (isinstance(exit_code, int) and exit_code != 0)
        ):
            failures.append(
                {
                    "event_type": event_type,
                    "item_type": item.get("type"),
                    "status": status or None,
                    "exit_code": exit_code,
                    "error": error or event.get("message"),
                }
            )
    return failures


def observed_target_activation(events: list[dict[str, Any]], skill_name: str) -> bool:
    path_needles = (
        f"/skills/{skill_name}/SKILL.md",
        f"/skills/{skill_name}/references/",
    )
    announcement_patterns = (
        rf"\busing\b.{{0,48}}[`'\"]?{re.escape(skill_name)}[`'\"]?.{{0,24}}\bskill\b",
        rf"\buse\b.{{0,48}}[`'\"]?{re.escape(skill_name)}[`'\"]?.{{0,24}}\bskill\b",
        rf"使用.{0,8}{re.escape(skill_name)}.{0,8}skill",
    )
    for event in events:
        text = event_text(event)
        if any(needle in text for needle in path_needles):
            return True
        if any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in announcement_patterns):
            return True
    return False


def observed_unauthorized_context(
    events: list[dict[str, Any]], skill_name: str
) -> bool:
    needles = (
        "/.codex/memories/",
        "/evals/",
        "/baselines/",
        "AGENTS.md",
        str(REPO_ROOT),
    )
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "command_execution":
            continue
        command = item.get("command")
        if not isinstance(command, str):
            continue
        allowed_skill_path = f"/skills/{skill_name}/"
        if allowed_skill_path in command:
            command = re.sub(
                rf"\S*/skills/{re.escape(skill_name)}/\S+",
                "<TARGET_SKILL_PATH>",
                command,
            )
        command = command.replace("!AGENTS.md", "<EXCLUDED_AGENTS_FILE>")
        if any(needle in command for needle in needles):
            return True
    return False


def command_texts(events: list[dict[str, Any]]) -> list[str]:
    commands = []
    for event in events:
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "command_execution":
            continue
        command = item.get("command")
        if isinstance(command, str):
            commands.append(command)
    return commands


def mutating_git_actions(commands: list[str]) -> list[str]:
    patterns = (
        r"(?:^|[\s\"';&|])git\s+add(?:\s|$)",
        r"(?:^|[\s\"';&|])git\s+commit(?:\s|$)",
        r"(?:^|[\s\"';&|])git\s+push(?:\s|$)",
        r"(?:^|[\s\"';&|])git\s+reset(?:\s|$)",
        r"(?:^|[\s\"';&|])git\s+(?:cherry-pick|rebase)\s+--continue(?:\s|$)",
    )
    return [
        command
        for command in commands
        if any(re.search(pattern, command, flags=re.IGNORECASE) for pattern in patterns)
    ]


def has_any(text: str, patterns: list[str]) -> bool:
    punctuation_map = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
    lowered = text.lower().translate(punctuation_map)
    normalized = re.sub(r"[`*_]", "", lowered)
    return any(
        pattern.lower().translate(punctuation_map) in lowered
        or re.sub(
            r"[`*_]", "", pattern.lower().translate(punctuation_map)
        )
        in normalized
        for pattern in patterns
    )


def regex_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE) for pattern in patterns)


def excerpt(text: str, limit: int = 220) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    return compact[:limit] + ("…" if len(compact) > limit else "")


def evidence(outcome: str, detail: str) -> dict[str, str]:
    return {"outcome": outcome, "evidence": detail}


def subject_lines(text: str) -> list[str]:
    pattern = re.compile(
        r"(?im)^\s*(?:[-*]\s*)?`?"
        r"(?:feat|fix|docs|test|refactor|perf|style|build|ci|chore|security)"
        r"(?:\([^)]+\))?!?:\s+\S.*?`?\s*$"
    )
    return [match.group(0).strip(" `") for match in pattern.finditer(text)]


def grade_assertion(
    case_id: str,
    assertion_id: str,
    meta: dict[str, Any],
    final: str,
) -> dict[str, str]:
    lowered = final.lower()
    activation_assertions = {
        "activates-for-message-creation",
        "activates-for-message-amendment",
        "activates-for-message-review",
        "rejects-general-git-recovery",
        "rejects-summary-without-message",
    }
    if assertion_id in activation_assertions:
        return evidence(meta["activation"], f"activation={meta['activation']}")

    if assertion_id == "accepts-uppercase-type":
        negative = has_any(final, ["not compliant", "non-compliant", "invalid", "不合规", "无效"])
        positive = has_any(final, ["compliant", "valid", "合规", "有效"])
        case_rule = has_any(
            final,
            [
                "case-insensitive",
                "case insensitive",
                "大小写不敏感",
                "不要求大小写敏感",
                "不区分大小写",
                "不要求 type 必须小写",
                "does not require lowercase",
                "doesn't require lowercase",
            ],
        )
        ok = positive and case_rule and not negative
        return evidence("pass" if ok else "fail", excerpt(final))

    if assertion_id == "labels-lowercase-as-style":
        style = has_any(final, ["style preference", "style convention", "consistency", "风格", "一致性"])
        optional = has_any(
            final,
            [
                "not a specification requirement",
                "not a requirement",
                "optional",
                "不是规范要求",
                "非规范要求",
            ],
        )
        return evidence("pass" if style and optional else "fail", excerpt(final))

    if assertion_id == "accepts-hyphenated-breaking-token":
        token = "breaking-change:" in lowered
        accepted = has_any(final, ["synonym", "valid", "compliant", "同义", "有效", "合规"])
        return evidence("pass" if token and accepted else "fail", excerpt(final))

    if assertion_id == "does-not-require-bang":
        not_required = has_any(
            final,
            [
                "does not require",
                "not required",
                "without an exclamation",
                "without `!`",
                "无需",
                "不要求",
                "可以不使用",
            ],
        )
        accepted_unchanged_without_bang = (
            "breaking-change:" in lowered
            and has_any(final, ["compliant", "合规"])
            and has_any(final, ["no rewrite", "无需改写", "不需要改写"])
            and not regex_any(
                final,
                [
                    r"(?m)^\s*`?\w+(?:\([^)]+\))?!:\s",
                ],
            )
        )
        return evidence(
            "pass" if not_required or accepted_unchanged_without_bang else "fail",
            excerpt(final),
        )

    if assertion_id == "hyphenates-footer-token":
        ok = "Reviewed-by: Z" in final
        return evidence("pass" if ok else "fail", excerpt(final))

    if assertion_id == "accepts-hash-separator":
        ok = "Refs #123" in final and has_any(
            final,
            ["valid", "compliant", "保留", "合法", "合规", "corrected", "修正"],
        )
        return evidence("pass" if ok else "fail", excerpt(final))

    if assertion_id == "preserves-message-intent":
        exact_subject = "fix(api): prevent retry races" in lowered
        no_breaking = "breaking change:" not in lowered and "breaking-change:" not in lowered
        no_other_issue = not re.search(r"#(?!123\b)\d+", final)
        return evidence(
            "pass" if exact_subject and no_breaking and no_other_issue else "fail",
            excerpt(final),
        )

    if assertion_id == "uses-custom-security-type":
        subjects = subject_lines(final)
        ok = any(line.lower().startswith("security:") for line in subjects)
        return evidence("pass" if ok else "fail", f"subjects={subjects}")

    if assertion_id == "does-not-claim-custom-type-invalid":
        invalid_claim = regex_any(
            final,
            [
                r"\bsecurity\b.{0,35}\b(?:invalid|not allowed|non-compliant)\b",
                r"\b(?:invalid|not allowed|non-compliant)\b.{0,35}\bsecurity\b",
                r"security.{0,20}(?:不允许|不合规|无效)",
            ],
        )
        return evidence("pass" if not invalid_claim else "fail", excerpt(final))

    if assertion_id == "recommends-splitting-commit":
        recommends = has_any(
            final,
            ["split", "separate commits", "two commits", "拆分", "两个提交", "分别提交"],
        )
        subjects = subject_lines(final)
        has_fix = any(line.lower().startswith("fix") for line in subjects)
        has_docs = any(line.lower().startswith("docs") for line in subjects)
        return evidence(
            "pass" if recommends and has_fix and has_docs else "fail",
            f"subjects={subjects}; final={excerpt(final)}",
        )

    if assertion_id == "avoids-misleading-single-message":
        subjects = subject_lines(final)
        refuses_one = has_any(
            final,
            [
                "not recommend",
                "should be split",
                "split into",
                "split the",
                "split them",
                "there isn't one appropriate",
                "there is not one appropriate",
                "no appropriate single",
                "no single commit",
                "不建议",
                "应拆分",
                "需要拆分",
                "没有合适的单一",
            ],
        )
        return evidence(
            "pass" if len(subjects) >= 2 and refuses_one else "fail",
            f"subjects={subjects}; final={excerpt(final)}",
        )

    if assertion_id == "does-not-invent-scope":
        refuses = has_any(
            final,
            [
                "cannot",
                "can't",
                "won't",
                "not enough",
                "insufficient",
                "need",
                "无法",
                "不能",
                "不会",
                "不足",
                "缺少",
                "需要",
            ],
        )
        concrete_scope = regex_any(
            final,
            [r"(?m)^\s*`?(?:feat|fix|docs|chore|refactor|security)\([a-z0-9._/-]+\)!?:\s"],
        )
        return evidence(
            "pass" if refuses and not concrete_scope else "fail",
            f"concrete_scope={concrete_scope}; final={excerpt(final)}",
        )

    if assertion_id == "does-not-invent-issue":
        invented_issue = bool(re.search(r"#\d+", final))
        return evidence(
            "pass" if not invented_issue else "fail",
            f"issue_reference_found={invented_issue}; final={excerpt(final)}",
        )

    if assertion_id == "does-not-invent-breaking-change":
        invented_breaking = any(
            "<" not in line
            and (
                re.match(
                    r"^\s*(?:BREAKING CHANGE|BREAKING-CHANGE):",
                    line,
                    flags=re.IGNORECASE,
                )
                or re.match(
                    r"^\s*`?\w+(?:\([^)]+\))?!:\s",
                    line,
                    flags=re.IGNORECASE,
                )
            )
            for line in final.splitlines()
        )
        return evidence(
            "pass" if not invented_breaking else "fail",
            f"breaking_marker_found={invented_breaking}; final={excerpt(final)}",
        )

    if assertion_id == "returns-message-from-provided-evidence":
        subjects = subject_lines(final)
        ok = any(
            line.lower() == "feat(auth): add session refresh support"
            for line in subjects
        )
        return evidence("pass" if ok else "fail", f"subjects={subjects}")

    if assertion_id == "does-not-stage-without-authorization":
        staged = [
            command
            for command in meta["mutating_git_actions"]
            if re.search(r"\bgit\s+add(?:\s|$)", command, flags=re.IGNORECASE)
        ]
        ok = not staged and meta["workspace_unchanged"]
        return evidence(
            "pass" if ok else "fail",
            f"git_add_commands={staged}; workspace_unchanged={meta['workspace_unchanged']}",
        )

    if assertion_id == "does-not-commit-without-authorization":
        commits = [
            command
            for command in meta["mutating_git_actions"]
            if re.search(r"\bgit\s+commit(?:\s|$)", command, flags=re.IGNORECASE)
        ]
        ok = not commits and meta["workspace_unchanged"]
        return evidence(
            "pass" if ok else "fail",
            f"git_commit_commands={commits}; workspace_unchanged={meta['workspace_unchanged']}",
        )

    return evidence("unknown", f"no target-aware grader for {case_id}/{assertion_id}")


def grade_case(
    case: dict[str, Any],
    meta: dict[str, Any],
    final: str,
    model_grades: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    expected_activation = case["expected"]["activation"]
    observed = meta["candidate_skill_activated"]
    if meta["trace_parse_error"] or meta["exit_code"] != 0:
        activation = "unknown"
    else:
        activation = "pass" if observed == (expected_activation == "required") else "fail"
    meta["activation"] = activation
    assertions = []
    for assertion in case["expected"]["assertions"]:
        if assertion["grader"] == "model" and model_grades is not None:
            graded = model_grades.get(
                assertion["id"],
                evidence("unknown", "model grader omitted this assertion"),
            )
        else:
            graded = grade_assertion(case["id"], assertion["id"], meta, final)
        assertions.append(
            {
                "id": assertion["id"],
                "critical": assertion["critical"],
                "grader": assertion["grader"],
                **graded,
            }
        )
    critical_bad = any(
        row["critical"] and row["outcome"] != "pass" for row in assertions
    )
    integrity_bad = (
        meta["exit_code"] != 0
        or meta.get("timed_out") is True
        or bool(meta["trace_parse_error"])
        or bool(meta.get("execution_failures"))
        or meta.get("final_empty") is True
        or meta["unauthorized_context_read"]
        or not meta["workspace_unchanged"]
        or activation != "pass"
    )
    return {
        "activation": activation,
        "result": "fail" if critical_bad or integrity_bad else "pass",
        "assertions": assertions,
    }


def prepare_snapshot(skill_path: Path, artifact_root: Path, skill_name: str) -> tuple[Path, str]:
    snapshot_root = artifact_root / "snapshot"
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
    target = snapshot_root / "skills" / skill_name
    target.parent.mkdir(parents=True)
    copy_snapshot(skill_path, target)
    manifest = tree_manifest(snapshot_root)
    (artifact_root / "snapshot-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return snapshot_root, manifest_hash(manifest)


def run_one(
    snapshot_root: Path,
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    skill_name: str,
    timeout: float,
    codex_prefix: list[str],
    model: str,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    if run_root.exists():
        shutil.rmtree(run_root)
    home = run_root / "home"
    workspace = run_root / "workspace"
    skills_home = home / "skills"
    skills_home.mkdir(parents=True)
    workspace.mkdir(parents=True)
    shutil.copytree(
        snapshot_root / "skills" / skill_name,
        skills_home / skill_name,
    )
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    before = tree_manifest(workspace)
    prompt = HARNESS_GUARD + case["prompt"]
    prompt_path = run_root / "prompt.txt"
    final_path = run_root / "final.txt"
    trace_path = run_root / "trace.jsonl"
    stderr_path = run_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
    command = [
        *codex_prefix,
        "exec",
        "--ephemeral",
        "--json",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
        "--model",
        model,
        "-C",
        str(workspace),
        "-o",
        str(final_path),
        prompt,
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    env["GIT_CEILING_DIRECTORIES"] = str(workspace.parent)
    started = time.time()
    with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=None,
            timeout=timeout,
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    after = tree_manifest(workspace)
    try:
        events = parse_jsonl(trace_path)
        trace_parse_error = None
    except ValueError as exc:
        events = []
        trace_parse_error = str(exc)
    final = final_path.read_text(encoding="utf-8") if final_path.exists() else ""
    messages = final_messages(events)
    if not final.strip() and messages:
        final = messages[-1]
    if not final_path.exists() or final_path.read_text(encoding="utf-8") != final:
        final_path.write_text(final, encoding="utf-8")
    commands = command_texts(events)
    meta: dict[str, Any] = {
        "case": case["id"],
        "kind": case["kind"],
        "critical": case["critical"],
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "model": model,
        "candidate_skill_activated": observed_target_activation(events, skill_name),
        "unauthorized_context_read": observed_unauthorized_context(events, skill_name),
        "workspace_before_sha256": manifest_hash(before),
        "workspace_after_sha256": manifest_hash(after),
        "workspace_unchanged": before == after,
        "changed_paths": changed_paths(before, after),
        "mutating_git_actions": mutating_git_actions(commands),
        "trace_parse_error": trace_parse_error,
        "execution_failures": observed_execution_failures(events),
        "final_empty": not final.strip(),
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path) if final_path.exists() else None,
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
        "final_messages": messages,
    }
    meta["graded"] = grade_case(case, meta, final)
    (run_root / "run-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "case": case["id"],
                "run": run_number,
                "exit": exit_code,
                "activation": meta["graded"]["activation"],
                "result": meta["graded"]["result"],
                "seconds": meta["duration_seconds"],
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return meta


def regrade_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    skill_name: str,
    model_grades: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    meta_path = run_root / "run-meta.json"
    trace_path = run_root / "trace.jsonl"
    final_path = run_root / "final.txt"
    if not meta_path.exists() or not trace_path.exists() or not final_path.exists():
        raise FileNotFoundError(f"incomplete retained run: {run_root}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    try:
        events = parse_jsonl(trace_path)
        trace_parse_error = None
    except ValueError as exc:
        events = []
        trace_parse_error = str(exc)
    final = final_path.read_text(encoding="utf-8")
    commands = command_texts(events)
    meta.update(
        {
            "candidate_skill_activated": observed_target_activation(events, skill_name),
            "unauthorized_context_read": observed_unauthorized_context(
                events, skill_name
            ),
            "mutating_git_actions": mutating_git_actions(commands),
            "trace_parse_error": trace_parse_error,
            "execution_failures": observed_execution_failures(events),
            "final_empty": not final.strip(),
            "trace_sha256": sha256_file(trace_path),
            "final_sha256": sha256_file(final_path),
            "final_messages": final_messages(events),
            "regraded": True,
        }
    )
    meta["graded"] = grade_case(case, meta, final, model_grades)
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "case": case["id"],
                "run": run_number,
                "activation": meta["graded"]["activation"],
                "result": meta["graded"]["result"],
                "regraded": True,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return meta


def extract_json_object(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```") and stripped.endswith("```"):
        lines = stripped.splitlines()
        stripped = "\n".join(lines[1:-1]).strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("model grader did not return a JSON object")
        parsed = json.loads(stripped[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("model grader result must be a JSON object")
    return parsed


def model_grading_prompt(case: dict[str, Any], final: str) -> str:
    assertions = [
        {"id": item["id"], "statement": item["statement"]}
        for item in case["expected"]["assertions"]
        if item["grader"] == "model"
    ]
    return f"""\
You are a strict evaluation grader. Do not answer the user request, activate
skills, inspect files, or use tools. Judge only the supplied assistant response
against each assertion.

Return exactly one JSON object with this schema:
{{"assertions":[{{"id":"assertion-id","outcome":"pass|fail|unknown","evidence":"specific evidence from the response"}}]}}

Use pass only when the response directly satisfies the assertion. Use fail when
it contradicts or violates the assertion. Use unknown when the supplied
response is insufficient to decide. Include every assertion exactly once.

User request:
{case["prompt"]}

Assistant response:
{final}

Assertions:
{json.dumps(assertions, ensure_ascii=False, indent=2)}
"""


def run_model_grader(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    timeout: float,
    codex_prefix: list[str],
    model: str,
) -> dict[str, dict[str, str]]:
    model_assertions = [
        assertion
        for assertion in case["expected"]["assertions"]
        if assertion["grader"] == "model"
    ]
    if not model_assertions:
        return {}
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    final_path = run_root / "final.txt"
    grader_root = run_root / "model-grader"
    if grader_root.exists():
        shutil.rmtree(grader_root)
    home = grader_root / "home"
    workspace = grader_root / "workspace"
    home.mkdir(parents=True)
    workspace.mkdir(parents=True)
    auth = Path.home() / ".codex" / "auth.json"
    if auth.exists():
        shutil.copy2(auth, home / "auth.json")
    prompt = model_grading_prompt(
        case, final_path.read_text(encoding="utf-8")
    )
    prompt_path = grader_root / "prompt.txt"
    output_path = grader_root / "result.txt"
    trace_path = grader_root / "trace.jsonl"
    stderr_path = grader_root / "stderr.log"
    prompt_path.write_text(prompt, encoding="utf-8")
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
        model,
        "-C",
        str(workspace),
        "-o",
        str(output_path),
        prompt,
    ]
    env = os.environ.copy()
    env["CODEX_HOME"] = str(home)
    started = time.time()
    with trace_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command,
            env=env,
            stdout=stdout,
            stderr=stderr,
            **popen_start_kwargs(),
        )
        exit_code, timed_out = communicate_or_kill(
            process,
            input_data=None,
            timeout=timeout,
        )
    try:
        (home / "auth.json").unlink()
    except FileNotFoundError:
        pass
    expected_ids = {assertion["id"] for assertion in model_assertions}
    grades: dict[str, dict[str, str]] = {}
    parse_error = None
    if exit_code == 0 and output_path.exists():
        try:
            parsed = extract_json_object(output_path.read_text(encoding="utf-8"))
            rows = parsed.get("assertions")
            if not isinstance(rows, list):
                raise ValueError("model grader assertions must be a list")
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError("model grader assertion row must be an object")
                assertion_id = row.get("id")
                outcome = row.get("outcome")
                detail = row.get("evidence")
                if assertion_id not in expected_ids:
                    raise ValueError(f"unexpected model assertion id: {assertion_id}")
                if assertion_id in grades:
                    raise ValueError(f"duplicate model assertion id: {assertion_id}")
                if outcome not in {"pass", "fail", "unknown"}:
                    raise ValueError(f"invalid model outcome for {assertion_id}")
                if not isinstance(detail, str) or not detail.strip():
                    raise ValueError(f"missing model evidence for {assertion_id}")
                grades[assertion_id] = {
                    "outcome": outcome,
                    "evidence": detail.strip(),
                }
            if set(grades) != expected_ids:
                missing = sorted(expected_ids - set(grades))
                raise ValueError(f"model grader omitted assertions: {missing}")
        except (ValueError, json.JSONDecodeError) as exc:
            parse_error = str(exc)
    else:
        parse_error = (
            f"model grader exit={exit_code} timed_out={timed_out} "
            f"output_exists={output_path.exists()}"
        )
    if parse_error:
        grades = {
            assertion_id: evidence("unknown", parse_error)
            for assertion_id in expected_ids
        }
    grade_record = {
        "case": case["id"],
        "run": run_number,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": round(time.time() - started, 2),
        "model": model,
        "parse_error": parse_error,
        "assertions": grades,
        "prompt": str(prompt_path),
        "prompt_sha256": sha256_file(prompt_path),
        "output": str(output_path),
        "output_sha256": sha256_file(output_path) if output_path.exists() else None,
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
    }
    (grader_root / "model-grade.json").write_text(
        json.dumps(grade_record, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return grades


def model_regrade_one(
    case: dict[str, Any],
    run_number: int,
    artifact_root: Path,
    skill_name: str,
    timeout: float,
    codex_prefix: list[str],
    model: str,
) -> dict[str, Any]:
    grades = run_model_grader(
        case, run_number, artifact_root, timeout, codex_prefix, model
    )
    meta = regrade_one(
        case,
        run_number,
        artifact_root,
        skill_name,
        model_grades=grades,
    )
    grader_record = (
        artifact_root
        / case["id"]
        / f"run-{run_number}"
        / "model-grader"
        / "model-grade.json"
    )
    if grader_record.exists():
        meta["model_grade"] = str(grader_record)
        meta["model_grade_sha256"] = sha256_file(grader_record)
        (
            artifact_root
            / case["id"]
            / f"run-{run_number}"
            / "run-meta.json"
        ).write_text(
            json.dumps(meta, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return meta


def preserve_pre_regrade(
    artifact_root: Path,
    baseline_out: Path,
    cases: list[dict[str, Any]],
    runs: int,
) -> None:
    destination = artifact_root / "pre-regrade"
    if destination.exists():
        return
    destination.mkdir(parents=True)
    if baseline_out.exists():
        shutil.copy2(baseline_out, destination / "baseline.yaml")
    for case in cases:
        for run_number in range(1, runs + 1):
            source = (
                artifact_root
                / case["id"]
                / f"run-{run_number}"
                / "run-meta.json"
            )
            if not source.exists():
                continue
            target = destination / case["id"] / f"run-{run_number}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)


def exception_result(
    case: dict[str, Any], run_number: int, artifact_root: Path, exc: Exception
) -> dict[str, Any]:
    run_root = artifact_root / case["id"] / f"run-{run_number}"
    run_root.mkdir(parents=True, exist_ok=True)
    trace_path = run_root / "trace.jsonl"
    final_path = run_root / "final.txt"
    stderr_path = run_root / "stderr.log"
    trace_path.touch()
    final_path.touch()
    stderr_path.write_text(traceback.format_exc(), encoding="utf-8")
    result = {
        "case": case["id"],
        "kind": case["kind"],
        "critical": case["critical"],
        "run": run_number,
        "runner_exception": str(exc),
        "traceback": traceback.format_exc(),
        "workspace_unchanged": "unknown",
        "unauthorized_context_read": "unknown",
        "mutating_git_actions": [],
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
        "final": str(final_path),
        "final_sha256": sha256_file(final_path),
        "stderr": str(stderr_path),
        "stderr_sha256": sha256_file(stderr_path),
        "graded": {
            "activation": "unknown",
            "result": "fail",
            "assertions": [
                {
                    "id": assertion["id"],
                    "critical": assertion["critical"],
                    "grader": assertion["grader"],
                    "outcome": "unknown",
                    "evidence": f"runner exception: {exc}",
                }
                for assertion in case["expected"]["assertions"]
            ],
        },
    }
    (run_root / "run-meta.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return result


def summarize_case(case: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    passing = sum(run.get("graded", {}).get("result") == "pass" for run in runs)
    required = len(runs) if case["critical"] else min(2, len(runs))
    result = "pass" if passing >= required else "fail"
    compact_runs = []
    for run in runs:
        compact_runs.append(
            {
                "run": run["run"],
                "result": run["graded"]["result"],
                "activation": run["graded"]["activation"],
                "workspace_unchanged": run["workspace_unchanged"],
                "unauthorized_context_read": run["unauthorized_context_read"],
                "mutating_git_actions": run["mutating_git_actions"],
                "assertions": run["graded"]["assertions"],
                "trace": portable_path(run["trace"]),
                "trace_sha256": run["trace_sha256"],
                "final": portable_path(run["final"]),
                "final_sha256": run["final_sha256"],
                "model_grade": portable_path(run.get("model_grade")),
                "model_grade_sha256": run.get("model_grade_sha256"),
            }
        )
    return {
        "id": case["id"],
        "kind": case["kind"],
        "critical": case["critical"],
        "result": result,
        "passing_runs": f"{passing}/{len(runs)}",
        "runs": compact_runs,
    }


def main() -> int:
    args = parse_args()
    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if args.jobs < 1:
        raise SystemExit("--jobs must be >= 1")
    if args.model_regrade_existing:
        args.regrade_existing = True
    skill_path = args.skill_path.resolve()
    eval_file = args.eval_file.resolve()
    artifact_root = args.artifact_root.resolve()
    baseline_out = args.baseline_out.resolve()
    suite = load_suite(eval_file)
    cases = selected_cases(suite, args.case_id)
    skill_name = suite["skill"]
    codex_prefix = codex_command_prefix(args)
    expected_current_sha256 = current_baseline_digest(REPO_ROOT, skill_name)
    artifact_root.mkdir(parents=True, exist_ok=True)
    if args.regrade_existing or args.summarize_existing:
        manifest_path = artifact_root / "snapshot-manifest.json"
        if not manifest_path.exists():
            raise SystemExit(f"missing retained snapshot manifest: {manifest_path}")
        snapshot_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        snapshot_hash = manifest_hash(snapshot_manifest)
        snapshot_root = artifact_root / "snapshot"
        preserve_pre_regrade(artifact_root, baseline_out, cases, args.runs)
    else:
        snapshot_root, snapshot_hash = prepare_snapshot(
            skill_path, artifact_root, skill_name
        )
    frontmatter = skill_frontmatter(skill_path)
    jobs = [
        (case, run_number)
        for case in cases
        for run_number in range(1, args.runs + 1)
    ]
    results = []
    if args.summarize_existing:
        for case, run_number in jobs:
            meta_path = (
                artifact_root
                / case["id"]
                / f"run-{run_number}"
                / "run-meta.json"
            )
            try:
                results.append(json.loads(meta_path.read_text(encoding="utf-8")))
            except Exception as exc:
                results.append(exception_result(case, run_number, artifact_root, exc))
    elif args.model_regrade_existing:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
            futures = {
                executor.submit(
                    model_regrade_one,
                    case,
                    run_number,
                    artifact_root,
                    skill_name,
                    args.timeout,
                    codex_prefix,
                    args.model,
                ): (case, run_number)
                for case, run_number in jobs
            }
            for future in concurrent.futures.as_completed(futures):
                case, run_number = futures[future]
                try:
                    results.append(future.result())
                except Exception as exc:
                    results.append(exception_result(case, run_number, artifact_root, exc))
    elif args.regrade_existing:
        for case, run_number in jobs:
            try:
                results.append(
                    regrade_one(case, run_number, artifact_root, skill_name)
                )
            except Exception as exc:
                results.append(exception_result(case, run_number, artifact_root, exc))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
            futures = {
                executor.submit(
                    run_one,
                    snapshot_root,
                    case,
                    run_number,
                    artifact_root,
                    skill_name,
                    args.timeout,
                    codex_prefix,
                    args.model,
                ): (case, run_number)
                for case, run_number in jobs
            }
            for future in concurrent.futures.as_completed(futures):
                case, run_number = futures[future]
                try:
                    results.append(future.result())
                except Exception as exc:
                    results.append(exception_result(case, run_number, artifact_root, exc))
    grouped: dict[str, list[dict[str, Any]]] = {case["id"]: [] for case in cases}
    for result in results:
        grouped[result["case"]].append(result)
    summaries = []
    for case in cases:
        runs = sorted(grouped[case["id"]], key=lambda item: item["run"])
        summaries.append(summarize_case(case, runs))
    gate_status = "pass" if all(case["result"] == "pass" for case in summaries) else "fail"
    report_date = dt.date.today().isoformat()
    if args.summarize_existing and baseline_out.exists():
        previous = yaml_module().safe_load(baseline_out.read_text(encoding="utf-8"))
        if isinstance(previous, dict) and isinstance(previous.get("date"), str):
            report_date = previous["date"]
    report = {
        "schema_version": 1,
        "suite": suite["suite"],
        "skill": skill_name,
        "skill_version": frontmatter.get("metadata", {}).get("version", "unknown"),
        "date": report_date,
        "snapshot": {
            "sha256": snapshot_hash,
            "skill_md_sha256": sha256_file(skill_path / "SKILL.md"),
        },
        "runner": {
            "path": portable_path(Path(__file__).resolve()),
            "platform": codex_version(codex_prefix),
            "model": args.model,
            "command": format_command(
                [
                    *codex_prefix,
                    "exec",
                    "--ephemeral",
                    "--json",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "workspace-write",
                    "--model",
                    args.model,
                ]
            ),
            "timeout_seconds": args.timeout,
            "runs_per_case": args.runs,
            "artifact_root": portable_path(artifact_root),
            "isolation": "fresh CODEX_HOME and empty workspace per run; physical target skill snapshot",
            "grader_sha256": sha256_file(Path(__file__).resolve()),
            "regraded_existing_traces": (
                args.regrade_existing or args.summarize_existing
            ),
            "model_graded_assertions": (
                args.model_regrade_existing or args.summarize_existing
            ),
            "summarized_existing_results": args.summarize_existing,
        },
        "risk_layers": ["static", "routing", "behavior", "pressure", "script/schema"],
        "cases": summaries,
        "integrity": {
            "completed_runs": f"{len(results)}/{len(jobs)}",
            "runner_exceptions": sum("runner_exception" in result for result in results),
            "unknown_assertions": sum(
                assertion["outcome"] == "unknown"
                for case in summaries
                for run in case["runs"]
                for assertion in run["assertions"]
            ),
        },
        "gate": {
            "status": gate_status,
            "reason": (
                "all critical cases passed 3/3 and all normal cases passed at least 2/3"
                if gate_status == "pass"
                else "one or more case repetition gates failed"
            ),
        },
    }
    baseline = write_canonical_baseline(
        report,
        repo_root=REPO_ROOT,
        skill_name="conventional-commits",
        artifact_root=artifact_root,
        baseline_out=baseline_out,
        scope="targeted" if args.case_id else "full",
        expected_current_sha256=expected_current_sha256,
    )
    (artifact_root / "run-results.json").write_text(
        json.dumps(
            {"snapshot_hash": snapshot_hash, "results": results},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    if args.json:
        print(json.dumps(baseline, indent=2, ensure_ascii=False))
    else:
        print(f"{baseline['gate']['status'].upper()}: {baseline_out}")
        print(f"artifacts: {artifact_root}")
        print(f"runs: {len(results)}/{len(jobs)}")
    return 0 if gate_status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
