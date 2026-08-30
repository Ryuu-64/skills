#!/usr/bin/env python3
"""Audit or synchronize local skill installation roots."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence


@dataclass(frozen=True)
class SkillState:
    path: Path
    fingerprint: str


@dataclass(frozen=True)
class Action:
    target_root: str
    skill: str
    action: str
    reason: str
    source_fingerprint: str = ""
    target_fingerprint: str = ""
    archive_path: str = ""
    applied: bool = False

    def to_dict(self) -> Dict[str, object]:
        values = asdict(self)
        return {
            "targetRoot": values["target_root"],
            "skill": values["skill"],
            "action": values["action"],
            "reason": values["reason"],
            "sourceFingerprint": values["source_fingerprint"],
            "targetFingerprint": values["target_fingerprint"],
            "archivePath": values["archive_path"],
            "applied": values["applied"],
        }


class FileOperations:
    def copytree(self, source: Path, destination: Path) -> None:
        shutil.copytree(source, destination, symlinks=True)

    def replace(self, source: Path, destination: Path) -> None:
        os.replace(source, destination)

    def remove_tree(self, path: Path) -> None:
        shutil.rmtree(path)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--target-root", required=True, action="append", type=Path)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true")
    scope.add_argument("--skill", action="append", default=[])
    parser.add_argument("--preserve-skill", action="append", default=[])
    parser.add_argument("--archive-root", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def resolved_directory(path: Path, label: str) -> Path:
    try:
        resolved = path.expanduser().resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"{label} does not exist or cannot be resolved: {path}: {exc}") from exc
    if not resolved.is_dir():
        raise ValueError(f"{label} is not a directory: {path}")
    return resolved


def is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def validate_topology(source: Path, targets: Sequence[Path], archive_root: Optional[Path]) -> None:
    for target in targets:
        if source == target or is_within(source, target) or is_within(target, source):
            raise ValueError(
                f"SourceRoot and TargetRoot must be separate, non-nested directories: "
                f"{source} :: {target}"
            )
    for index, target in enumerate(targets):
        for other in targets[index + 1 :]:
            if target == other or is_within(target, other) or is_within(other, target):
                raise ValueError(f"TargetRoot entries must be separate and non-nested: {target} :: {other}")
    if archive_root is not None and (archive_root == source or is_within(archive_root, source)):
        raise ValueError(f"ArchiveRoot must not be the source or inside it: {archive_root}")


def fingerprint_directory(root: Path) -> str:
    digest = hashlib.sha256()
    if root.is_symlink():
        digest.update(b"L\0")
        digest.update(os.readlink(str(root)).encode("utf-8", errors="surrogateescape"))
        return digest.hexdigest()

    for current, directory_names, file_names in os.walk(root, followlinks=False):
        directory_names[:] = sorted(name for name in directory_names if name != ".git")
        file_names.sort()
        current_path = Path(current)

        for name in directory_names:
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                digest.update(f"L\0{relative}\0".encode("utf-8"))
                digest.update(os.readlink(str(path)).encode("utf-8", errors="surrogateescape"))
            else:
                digest.update(f"D\0{relative}\0".encode("utf-8"))

        for name in file_names:
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            if ".git" in path.relative_to(root).parts:
                continue
            if path.is_symlink():
                digest.update(f"L\0{relative}\0".encode("utf-8"))
                digest.update(os.readlink(str(path)).encode("utf-8", errors="surrogateescape"))
                continue
            digest.update(f"F\0{relative}\0".encode("utf-8"))
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
    return digest.hexdigest()


def reject_casefold_collisions(paths: Iterable[Path], label: str) -> None:
    names: Dict[str, str] = {}
    for path in paths:
        folded = path.name.casefold()
        previous = names.get(folded)
        if previous is not None and previous != path.name:
            raise ValueError(
                f"{label} contains skill names that collide on case-insensitive filesystems: "
                f"{previous!r} and {path.name!r}"
            )
        names[folded] = path.name


def discover_skills(
    root: Path,
    label: str,
    authoritative: bool = False,
) -> Dict[str, SkillState]:
    candidates = [
        child
        for child in root.iterdir()
        if not child.name.startswith(".") and (child / "SKILL.md").is_file()
    ]
    if authoritative:
        symlinked = [child.name for child in candidates if child.is_symlink()]
        if symlinked:
            raise ValueError(
                f"{label} contains a symlinked authoritative skill: "
                f"{', '.join(sorted(symlinked))}"
            )
    reject_casefold_collisions(candidates, label)
    return {
        child.name: SkillState(path=child, fingerprint=fingerprint_directory(child))
        for child in sorted(candidates, key=lambda item: item.name)
    }


def plan_target(
    source_skills: Dict[str, SkillState],
    target: Path,
    preserve: Sequence[str],
    selected_only: bool = False,
) -> List[Action]:
    target_skills = discover_skills(target, f"TargetRoot {target}")
    source_by_casefold = {name.casefold(): name for name in source_skills}
    for target_name in target_skills:
        source_name = source_by_casefold.get(target_name.casefold())
        if source_name is not None and source_name != target_name:
            raise ValueError(
                f"SourceRoot and TargetRoot contain skill names that differ only by case: "
                f"{source_name!r} and {target_name!r}"
            )
    preserved = {name.casefold() for name in preserve if name.strip()}
    actions: List[Action] = []

    for skill_name in sorted(source_skills):
        source_skill = source_skills[skill_name]
        target_skill = target_skills.get(skill_name)
        if target_skill is None:
            actions.append(
                Action(
                    target_root=str(target),
                    skill=skill_name,
                    action="missing",
                    reason="source skill is absent from target",
                    source_fingerprint=source_skill.fingerprint,
                )
            )
        elif source_skill.fingerprint == target_skill.fingerprint:
            actions.append(
                Action(
                    target_root=str(target),
                    skill=skill_name,
                    action="synced",
                    reason="target fingerprint matches source",
                    source_fingerprint=source_skill.fingerprint,
                    target_fingerprint=target_skill.fingerprint,
                )
            )
        else:
            actions.append(
                Action(
                    target_root=str(target),
                    skill=skill_name,
                    action="mismatch",
                    reason="target fingerprint differs from source",
                    source_fingerprint=source_skill.fingerprint,
                    target_fingerprint=target_skill.fingerprint,
                )
            )

    if selected_only:
        return actions

    for skill_name in sorted(set(target_skills) - set(source_skills)):
        target_skill = target_skills[skill_name]
        if skill_name.casefold() in preserved:
            action = "preserved"
            reason = "target-only skill is explicitly preserved"
        else:
            action = "extra"
            reason = "target active skill is absent from source and not preserved"
        actions.append(
            Action(
                target_root=str(target),
                skill=skill_name,
                action=action,
                reason=reason,
                target_fingerprint=target_skill.fingerprint,
            )
        )
    return actions


def run_identifier() -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    return f"{timestamp}-{uuid.uuid4().hex[:8]}"


def nearest_existing_ancestor(path: Path) -> Path:
    candidate = path
    while not candidate.exists():
        if candidate.parent == candidate:
            raise ValueError(f"Cannot find an existing ancestor for archive path: {path}")
        candidate = candidate.parent
    return candidate


def archive_base_for(target: Path, archive_root: Optional[Path], run_id: str) -> Path:
    if archive_root is None:
        return target / ".archived-source-skills" / run_id
    target_key = hashlib.sha256(str(target).encode("utf-8")).hexdigest()[:12]
    return archive_root / f"{target.name}-{target_key}" / run_id


def require_same_filesystem(target: Path, archive_base: Path) -> None:
    archive_device = nearest_existing_ancestor(archive_base).stat().st_dev
    target_device = target.stat().st_dev
    if archive_device != target_device:
        raise ValueError(
            f"ArchiveRoot must be on the same filesystem as TargetRoot for atomic recovery: "
            f"{archive_base} :: {target}"
        )


def stage_skill(
    source_skill: SkillState,
    target: Path,
    skill_name: str,
    operations: FileOperations,
) -> Path:
    stage = target / f".{skill_name}.sync-{uuid.uuid4().hex}"
    operations.copytree(source_skill.path, stage)
    staged_fingerprint = fingerprint_directory(stage)
    if staged_fingerprint != source_skill.fingerprint:
        operations.remove_tree(stage)
        raise RuntimeError(
            f"Staged fingerprint mismatch for {skill_name}: "
            f"{staged_fingerprint} != {source_skill.fingerprint}"
        )
    return stage


def verify_planned_target(action: Action, target_path: Path) -> None:
    if action.action == "missing":
        if target_path.exists() or target_path.is_symlink():
            raise RuntimeError(f"Target changed after planning; expected missing skill: {target_path}")
        return
    if not target_path.exists() and not target_path.is_symlink():
        raise RuntimeError(f"Target changed after planning; skill disappeared: {target_path}")
    current = fingerprint_directory(target_path)
    if current != action.target_fingerprint:
        raise RuntimeError(
            f"Target changed after planning for {action.skill}: "
            f"{current} != {action.target_fingerprint}"
        )


def apply_target(
    source_skills: Dict[str, SkillState],
    target: Path,
    preserve: Sequence[str],
    archive_root: Optional[Path],
    run_id: str,
    operations: FileOperations,
    selected_only: bool = False,
) -> List[Action]:
    planned = plan_target(source_skills, target, preserve, selected_only)
    archive_base = archive_base_for(target, archive_root, run_id)
    if any(action.action in {"mismatch", "extra"} for action in planned):
        require_same_filesystem(target, archive_base)

    results: List[Action] = list(planned)
    for action in planned:
        target_path = target / action.skill
        if action.action in {"synced", "preserved"}:
            continue

        verify_planned_target(action, target_path)
        if action.action == "missing":
            stage = stage_skill(source_skills[action.skill], target, action.skill, operations)
            try:
                operations.replace(stage, target_path)
            except BaseException:
                if stage.exists():
                    operations.remove_tree(stage)
                raise
            results.append(
                Action(
                    target_root=str(target),
                    skill=action.skill,
                    action="synced",
                    reason="installed verified staged copy",
                    source_fingerprint=action.source_fingerprint,
                    target_fingerprint=fingerprint_directory(target_path),
                    applied=True,
                )
            )
            continue

        archive_path = archive_base / action.skill
        if archive_path.exists() or archive_path.is_symlink():
            raise RuntimeError(f"Archive destination already exists: {archive_path}")

        if action.action == "extra":
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            operations.replace(target_path, archive_path)
            results.append(
                Action(
                    target_root=str(target),
                    skill=action.skill,
                    action="archived",
                    reason="moved target-only active skill to recoverable archive",
                    target_fingerprint=action.target_fingerprint,
                    archive_path=str(archive_path),
                    applied=True,
                )
            )
            continue

        stage = stage_skill(source_skills[action.skill], target, action.skill, operations)
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        operations.replace(target_path, archive_path)
        try:
            operations.replace(stage, target_path)
        except BaseException as promote_error:
            try:
                operations.replace(archive_path, target_path)
            except BaseException as rollback_error:
                raise RuntimeError(
                    f"Promote and rollback both failed for {action.skill}; "
                    f"staged copy remains at {stage}, archive remains at {archive_path}: "
                    f"promote={promote_error}; rollback={rollback_error}"
                ) from promote_error
            if stage.exists():
                operations.remove_tree(stage)
            raise RuntimeError(
                f"Promote failed for {action.skill}; previous target was restored: {promote_error}"
            ) from promote_error
        results.append(
            Action(
                target_root=str(target),
                skill=action.skill,
                action="synced",
                reason="promoted verified staged copy after archiving previous target",
                source_fingerprint=action.source_fingerprint,
                target_fingerprint=fingerprint_directory(target_path),
                archive_path=str(archive_path),
                applied=True,
            )
        )
    return results


def build_report(
    args: argparse.Namespace,
    operations: Optional[FileOperations] = None,
) -> Dict[str, object]:
    operations = operations or FileOperations()
    source = resolved_directory(args.source_root, "SourceRoot")
    targets = [resolved_directory(path, "TargetRoot") for path in args.target_root]
    archive_root = args.archive_root.expanduser().resolve() if args.archive_root else None
    validate_topology(source, targets, archive_root)

    source_skills = discover_skills(source, f"SourceRoot {source}", authoritative=True)
    source_fingerprints = {
        name: state.fingerprint for name, state in source_skills.items()
    }
    selected_only = bool(args.skill)
    if selected_only:
        missing = sorted(set(args.skill) - set(source_skills))
        if missing:
            raise ValueError(f"Selected skill not found in SourceRoot: {', '.join(missing)}")
        source_skills = {name: source_skills[name] for name in set(args.skill)}
    actions: List[Action] = []
    run_id = run_identifier()
    if args.apply:
        for target in targets:
            actions.extend(
                apply_target(
                    source_skills,
                    target,
                    args.preserve_skill,
                    archive_root,
                    run_id,
                    operations,
                    selected_only,
                )
            )
        current_source = discover_skills(source, f"SourceRoot {source}", authoritative=True)
        current_fingerprints = {
            name: state.fingerprint for name, state in current_source.items()
        }
        if current_fingerprints != source_fingerprints:
            raise RuntimeError("SourceRoot changed during apply")
    else:
        for target in targets:
            actions.extend(
                plan_target(
                    source_skills,
                    target,
                    args.preserve_skill,
                    selected_only,
                )
            )
    return {
        "schemaVersion": 1,
        "status": "ok",
        "mode": "apply" if args.apply else "dry-run",
        "sourceRoot": str(source),
        "targetRoots": [str(target) for target in targets],
        "sourceFingerprints": source_fingerprints,
        "runId": run_id,
        "actions": [action.to_dict() for action in actions],
    }


def emit(report: Dict[str, object], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    for action in report.get("actions", []):
        print(
            f"{action['action']:10} {action['skill']} "
            f"target={action['targetRoot']} reason={action['reason']}"
        )


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        report = build_report(args)
    except (OSError, RuntimeError, ValueError) as exc:
        error = {"schemaVersion": 1, "status": "error", "error": str(exc)}
        emit(error, args.json)
        return 2
    emit(report, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
