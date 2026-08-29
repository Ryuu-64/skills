from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


REPO = Path(__file__).resolve().parents[1]
RUNNER = REPO / "evals/_shared/harbor/run_suite.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_harbor_suite", RUNNER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_generated_suites_have_one_complete_runner_contract() -> None:
    runner = load_runner()

    for name, package in runner.GENERATED_SUITES.items():
        root = REPO / "evals" / name
        assert (root / "cases.yaml").is_file()
        assert (root / "harbor/job.yaml").is_file()
        assert (root / "harbor/validate_generated_tasks.py").is_file()
        assert (root / "harbor/adapter/src" / package / "main.py").is_file()


def test_shared_image_builds_match_all_local_harbor_base_tags() -> None:
    runner = load_runner()
    declared = {tag for _, tag in runner.IMAGE_BUILDS}
    referenced = {
        line.removeprefix("FROM ").split(" AS ", 1)[0]
        for dockerfile in (REPO / "evals").rglob("Dockerfile")
        for line in dockerfile.read_text(encoding="utf-8").splitlines()
        if line.startswith("FROM local/skills-harbor-")
    }

    assert referenced <= declared
    assert all(dockerfile.is_file() for dockerfile, _ in runner.IMAGE_BUILDS)


def test_prepare_only_is_parsed_by_the_runner(monkeypatch) -> None:
    runner = load_runner()
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_suite.py", "research", "--prepare-only", "--", "--n-tasks", "1"],
    )

    args = runner.parse_args()

    assert args.suite == "research"
    assert args.prepare_only is True
    assert args.harbor_args == ["--n-tasks", "1"]
