#!/usr/bin/env python3
"""Contract tests for the shared Harbor adapter runner."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "skill-writing" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from harbor_adapter_runner import (  # noqa: E402
    adapter_module_name,
    run_harbor_adapter,
)


class HarborAdapterRunnerTest(unittest.TestCase):
    def fixture(self, root: Path) -> None:
        harbor_root = root / "evals/demo/harbor"
        adapter_source = harbor_root / "adapter/src"
        adapter_source.mkdir(parents=True)
        (harbor_root / "adapter/pyproject.toml").write_text(
            """[project]
name = "demo-harbor-adapter"
version = "1"

[project.scripts]
demo-harbor-adapter = "demo_harbor_adapter.main:main"
""",
            encoding="utf-8",
        )
        (harbor_root / "validate_generated_tasks.py").write_text(
            "", encoding="utf-8"
        )
        (harbor_root / "job.yaml").write_text("datasets: []\n", encoding="utf-8")

    def test_adapter_module_name_uses_project_script(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture(root)

            module_name = adapter_module_name(
                root / "evals/demo/harbor/adapter/pyproject.toml"
            )

        self.assertEqual(module_name, "demo_harbor_adapter.main")

    def test_runner_generates_validates_then_delegates_to_harbor(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture(root)
            completed = Mock(returncode=0)
            with patch(
                "harbor_adapter_runner.shutil.which",
                return_value="/opt/harbor/bin/harbor",
            ), patch(
                "harbor_adapter_runner.shutil.rmtree"
            ) as remove_generated, patch(
                "harbor_adapter_runner.subprocess.run",
                side_effect=[completed, completed, completed],
            ) as run:
                result = run_harbor_adapter(
                    root,
                    "demo",
                    harbor_executable="harbor-custom",
                    harbor_arguments=["--", "--job-name", "demo-job"],
                )

        self.assertEqual(result, 0)
        generated_tasks = root / "evals/demo/artifacts/generated-tasks"
        remove_generated.assert_called_once_with(generated_tasks, ignore_errors=True)
        self.assertEqual(
            run.call_args_list[0].args[0],
            [
                sys.executable,
                "-m",
                "demo_harbor_adapter.main",
                "--output-dir",
                str(generated_tasks),
            ],
        )
        self.assertEqual(
            run.call_args_list[1].args[0],
            [
                "/opt/harbor/bin/python",
                str(root / "evals/demo/harbor/validate_generated_tasks.py"),
                str(generated_tasks),
            ],
        )
        self.assertEqual(
            run.call_args_list[2].args[0],
            [
                "/opt/harbor/bin/harbor",
                "run",
                "-c",
                str(root / "evals/demo/harbor/job.yaml"),
                "--job-name",
                "demo-job",
            ],
        )

    def test_generation_failure_stops_before_validation_and_harbor(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.fixture(root)
            with patch(
                "harbor_adapter_runner.subprocess.run",
                return_value=Mock(returncode=7),
            ) as run:
                result = run_harbor_adapter(
                    root,
                    "demo",
                    harbor_executable="harbor",
                    harbor_arguments=[],
                )

        self.assertEqual(result, 7)
        self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
