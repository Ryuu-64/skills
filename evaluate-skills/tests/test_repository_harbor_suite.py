from __future__ import annotations

from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

import pytest


REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "evaluate-skills/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import evaluate  # noqa: E402
import repository_harbor_suite as runner  # noqa: E402


def test_generated_suites_have_one_complete_runner_contract() -> None:
    for name, package in runner.GENERATED_SUITES.items():
        root = REPO / name / "evals"
        assert (root / "cases.yaml").is_file()
        assert (root / "harbor/job.yaml").is_file()
        assert (root / "harbor/adapter/src" / package / "main.py").is_file()


def test_shared_image_builds_match_all_local_harbor_base_tags() -> None:
    declared = {tag for _, tag in runner.IMAGE_BUILDS}
    referenced = {
        line.removeprefix("FROM ").split(" AS ", 1)[0]
        for dockerfile in REPO.glob("*/evals/**/Dockerfile")
        for line in dockerfile.read_text(encoding="utf-8").splitlines()
        if line.startswith("FROM local/skills-harbor-")
    }

    assert referenced <= declared
    assert all(dockerfile.is_file() for dockerfile, _ in runner.IMAGE_BUILDS)


def test_runtime_skill_injection_excludes_authoring_only_directories() -> None:
    with tempfile.TemporaryDirectory() as temp:
        runtime = Path(temp)
        runner.materialize_runtime_job(REPO / "research/evals", runtime)

        copied_skills = list((runtime / "skills").iterdir())
        assert copied_skills
        for skill in copied_skills:
            assert not (skill / "evals").exists()
            assert not (skill / "tests").exists()
            assert not list(skill.rglob("__pycache__"))
            assert not list(skill.rglob("*.pyc"))


def test_repository_suite_is_parsed_by_the_evaluate_entrypoint() -> None:
    args = evaluate.parse_args(
        [
            "repository-suite",
            "research",
            "--",
            "--n-tasks",
            "1",
        ]
    )

    assert args.mode == "repository-suite"
    assert args.suite == "research"
    assert args.harbor_args == ["--n-tasks", "1"]


def test_repository_suite_module_has_no_second_cli_entrypoint() -> None:
    assert not hasattr(runner, "main")
    assert not hasattr(runner, "parse_args")


def test_repository_suite_checks_harbor_before_generation(monkeypatch) -> None:
    def reject_runtime() -> str:
        raise RuntimeError("wrong Harbor version")

    monkeypatch.setattr(
        runner,
        "require_harbor_runtime",
        reject_runtime,
    )
    monkeypatch.setattr(
        runner,
        "generate_suite_tasks",
        lambda *_args: pytest.fail("task generation must not start"),
    )

    with pytest.raises(RuntimeError, match="wrong Harbor version"):
        runner.run_repository_suite(
            SimpleNamespace(suite="research", harbor_args=[])
        )


def test_evaluate_entrypoint_dispatches_repository_suite(monkeypatch) -> None:
    observed = []

    def fake_run(args):
        observed.append(args.suite)
        return 0

    monkeypatch.setattr(evaluate, "run_repository_suite", fake_run)

    result = evaluate.main(["repository-suite", "research"])

    assert result == 0
    assert observed == ["research"]
