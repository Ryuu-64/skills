#!/usr/bin/env python3
"""Build self-contained Harbor datasets from compact evaluation cases."""

from __future__ import annotations

import argparse
import shutil
from collections import Counter
from pathlib import Path


HARBOR_ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = HARBOR_ROOT.parents[1]
CASES_ROOT = HARBOR_ROOT / "cases"
SHARED_ROOT = HARBOR_ROOT / "shared"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "artifacts" / "harbor" / "generated-datasets"

THREE_STATE_SKILLS = {
    "delivery-partner",
    "diagnose",
    "docs-audit",
    "durable-context-placement",
    "durable-docs-writing",
    "plain-language",
    "premise-audit",
    "product-partner",
    "research",
}
BARE_REWARDKIT_SKILLS = {"review-changes", "verify-changes"}
CRITERIA_MODULES = ("skill_eval_criteria",)
THREE_STATE_MODULES = (
    "skill_eval_criteria",
    "skill_eval_imports",
    "skill_eval_three_state",
)


def discover_cases(skills: set[str] | None = None) -> list[Path]:
    cases = sorted(path.parent for path in CASES_ROOT.glob("*/*/task.toml"))
    if skills is None:
        return cases
    available = {case.parent.name for case in cases}
    if missing := sorted(skills - available):
        raise ValueError("unknown skill dataset(s): " + ", ".join(missing))
    return [case for case in cases if case.parent.name in skills]


def profile_for(case: Path) -> tuple[str, bool, tuple[str, ...], str]:
    skill = case.parent.name
    include_codex = (case / "tests" / "semantic" / "judge.toml").is_file()
    if skill in THREE_STATE_SKILLS:
        name = "three-state-codex" if include_codex else "three-state"
        return (
            name,
            include_codex,
            THREE_STATE_MODULES,
            "python /opt/skills-eval/skill_eval_three_state.py /tests",
        )
    if skill in BARE_REWARDKIT_SKILLS:
        return "rewardkit-codex-bare", include_codex, (), "rewardkit /tests"
    name = "rewardkit-codex" if include_codex else "rewardkit"
    return name, include_codex, CRITERIA_MODULES, "rewardkit /tests"


def _conditional(text: str, name: str, enabled: bool) -> str:
    before, remainder = text.split(f"@@{name}@@", 1)
    body, after = remainder.split(f"@@END_{name}@@", 1)
    return before + (body if enabled else "") + after


def _copy_shared_task_tests(source: Path, tests: Path) -> None:
    if not source.is_dir():
        return
    for shared_file in sorted(path for path in source.rglob("*") if path.is_file()):
        relative = shared_file.relative_to(source)
        if (
            "__pycache__" in relative.parts
            or shared_file.suffix == ".pyc"
            or shared_file.name == ".DS_Store"
        ):
            continue
        destination = tests / relative
        if destination.exists():
            raise FileExistsError(
                f"shared task test would overwrite existing file: {destination}"
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(shared_file, destination)


def _render(case: Path, output: Path) -> str:
    profile, include_codex, modules, command = profile_for(case)
    tests = output / "tests"
    for module in modules:
        shutil.copyfile(
            SHARED_ROOT / "verifier" / f"{module}.py",
            tests / f"{module}.py.inc",
        )

    dockerfile = (SHARED_ROOT / "templates" / "Dockerfile").read_text()
    dockerfile = _conditional(dockerfile, "CODEX_BUILD", include_codex)
    dockerfile = _conditional(dockerfile, "CODEX_RUNTIME", include_codex)
    dockerfile = dockerfile.replace(
        "@@SHARED_MODULE_COPIES@@",
        "\n".join(
            f"COPY {module}.py.inc /opt/skills-eval/{module}.py"
            for module in modules
        ),
    ).replace(
        "@@PYTHONPATH@@",
        "ENV PYTHONPATH=/opt/skills-eval:/tests" if modules else "",
    )
    while "\n\n\n" in dockerfile:
        dockerfile = dockerfile.replace("\n\n\n", "\n\n")
    (tests / "Dockerfile").write_text(dockerfile.strip() + "\n")

    test_script = (SHARED_ROOT / "templates" / "test.sh").read_text()
    (tests / "test.sh").write_text(test_script.replace("@@COMMAND@@", command))
    return profile


def _prepare_output(output: Path, overwrite: bool) -> None:
    resolved = output.resolve()
    protected = (HARBOR_ROOT.resolve(), (REPOSITORY_ROOT / ".git").resolve())
    if (
        resolved in {Path(resolved.anchor), REPOSITORY_ROOT.resolve()}
        or any(root == resolved or root in resolved.parents for root in protected)
    ):
        raise ValueError(f"refusing unsafe output directory: {resolved}")
    if output.exists():
        if resolved != DEFAULT_OUTPUT.resolve() and not overwrite:
            raise FileExistsError(f"{output} exists; pass --overwrite to replace it")
        shutil.rmtree(output)
    output.mkdir(parents=True)


def materialize(
    output: Path, *, skills: set[str] | None = None, overwrite: bool = False
) -> Counter[str]:
    cases = discover_cases(skills)
    if not cases:
        raise ValueError("no evaluation cases selected")
    _prepare_output(output, overwrite)
    profiles: Counter[str] = Counter()
    for case in cases:
        destination = output / case.relative_to(CASES_ROOT)
        shutil.copytree(
            case,
            destination,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
        profile = _render(case, destination)
        _copy_shared_task_tests(
            SHARED_ROOT / "task-tests" / case.parent.name,
            destination / "tests",
        )
        profiles[profile] += 1
    return profiles


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", action="append", dest="skills")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    profiles = materialize(
        args.output_dir,
        skills=set(args.skills) if args.skills else None,
        overwrite=args.overwrite,
    )
    print(f"materialized {sum(profiles.values())} task(s) into {args.output_dir}")


if __name__ == "__main__":
    main()
