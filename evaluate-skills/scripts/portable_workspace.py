"""Materialize an isolated repository-shaped workspace for a portable Harbor run."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Sequence

from skill_validation.common import yaml_module


SKILL_ROOT = Path(__file__).resolve().parents[1]


def _skill_name(skill_path: Path) -> str:
    text = (skill_path / "SKILL.md").read_text(encoding="utf-8-sig")
    if not text.startswith("---"):
        raise ValueError(f"SKILL.md has no YAML frontmatter: {skill_path}")
    _, frontmatter, _ = text.split("---", 2)
    value = yaml_module().safe_load(frontmatter)
    name = value.get("name") if isinstance(value, dict) else None
    if not isinstance(name, str) or not name:
        raise ValueError(f"SKILL.md has no valid name: {skill_path}")
    return name


def _reject_symlinks(root: Path, label: str) -> None:
    links = sorted(path for path in root.rglob("*") if path.is_symlink())
    if links:
        relative = ", ".join(path.relative_to(root).as_posix() for path in links[:5])
        raise ValueError(f"{label} contains unsupported symlinks: {relative}")


def _copy_skill(
    source: Path,
    destination: Path,
    *,
    exclude_development_resources: bool = False,
) -> None:
    ignored = [".git", "__pycache__", "*.pyc", "artifacts", "baselines"]
    if exclude_development_resources:
        ignored.extend(["tests", "evals"])
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns(*ignored),
    )


def materialize_workspace(
    skill_path: Path,
    suite_path: Path,
    artifact_dir: Path,
    *,
    adjacent_skill_paths: Sequence[Path] = (),
) -> tuple[Path, str]:
    target = skill_path.resolve()
    suite = suite_path.resolve()
    artifacts = artifact_dir.resolve()
    if not target.is_dir() or not (target / "SKILL.md").is_file():
        raise ValueError(f"target must contain SKILL.md: {target}")
    if not suite.exists():
        raise ValueError(f"evaluation suite does not exist: {suite}")
    if (
        artifacts == target
        or artifacts.is_relative_to(target)
        or target.is_relative_to(artifacts)
    ):
        raise ValueError("artifact directory and target skill must not contain each other")
    _reject_symlinks(target, "target skill")
    if suite.is_dir():
        _reject_symlinks(suite, "evaluation suite")

    workspace = artifacts / "workspace"
    if workspace.exists():
        raise ValueError(f"artifact workspace already exists: {workspace}")
    artifacts.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".workspace-", dir=artifacts))
    try:
        name = _skill_name(target)
        _copy_skill(target, staging / name)

        eval_root = staging / "evals" / name
        eval_root.parent.mkdir(parents=True)
        if suite.is_dir():
            shutil.copytree(
                suite,
                eval_root,
                ignore=shutil.ignore_patterns("artifacts"),
            )
        else:
            eval_root.mkdir()
            shutil.copy2(suite, eval_root / "cases.yaml")

        for adjacent in adjacent_skill_paths:
            source = adjacent.resolve()
            adjacent_name = _skill_name(source)
            destination = staging / adjacent_name
            if destination.exists():
                raise ValueError(
                    f"duplicate skill name in evaluation workspace: {adjacent_name}"
                )
            _reject_symlinks(source, f"adjacent skill {adjacent_name}")
            _copy_skill(source, destination)

        if name != "evaluate-skills":
            _copy_skill(
                SKILL_ROOT,
                staging / "evaluate-skills",
                exclude_development_resources=True,
            )
        staging.rename(workspace)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return workspace, name
