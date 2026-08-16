from __future__ import annotations

import argparse
from contextlib import redirect_stderr
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from baseline_contract import sha256_tree  # noqa: E402
from evaluate import parse_args  # noqa: E402
from harbor_behavior import behavior_report  # noqa: E402
from portable_workspace import materialize_workspace  # noqa: E402
from target_checks import target_check_report  # noqa: E402


def write_skill(path: Path, name: str = "portable-demo") -> None:
    path.mkdir(parents=True)
    (path / "SKILL.md").write_text(
        f"""---
name: {name}
description: Use when checking a portable evaluator target.
metadata:
  version: \"1.0.0\"
  source: Test fixture
---

# Portable Demo

Return a bounded result.
""",
        encoding="utf-8",
    )


def write_harbor_suite(path: Path) -> None:
    task = path / "harbor" / "tasks" / "routes-demo"
    task.mkdir(parents=True)
    (path / "harbor" / "job.yaml").write_text(
        "n_attempts: 1\nretry:\n  max_retries: 0\n",
        encoding="utf-8",
    )
    (task / "case.yaml").write_text(
        """id: routes-demo
kind: routing
critical: true
activation: required
assertions: []
""",
        encoding="utf-8",
    )
    (task / "instruction.md").write_text("Use the demo skill.\n", encoding="utf-8")


class PortableEvaluationTests(unittest.TestCase):
    def test_validate_reports_a_missing_target_without_repository_assumptions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing-skill"

            report = target_check_report(missing)

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["errors"][0]["code"], "target.skill_missing")

    def test_validate_accepts_a_non_git_skill_and_preserves_every_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "standalone" / "portable-demo"
            write_skill(target)
            before = sha256_tree(target)

            report = target_check_report(target)

            self.assertEqual(report["status"], "pass", report["errors"])
            self.assertEqual(report["target"]["git_commit"], "unknown")
            self.assertEqual(report["target"]["tree_sha256"], before)
            self.assertEqual(sha256_tree(target), before)
            self.assertEqual(report["behavior"]["status"], "not_run")

    def test_validate_binds_an_external_suite_without_writing_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "portable-demo"
            suite = root / "cases.yaml"
            write_skill(target)
            suite.write_text(
                """schema_version: 1
suite: portable-demo
skill: portable-demo
visibility: public
cases:
  - id: routes-portable-demo
    kind: routing
    critical: true
    prompt: Use the portable demo.
    expected:
      activation: required
      assertions:
        - id: activates-portable-demo
          statement: The portable demo activates.
          grader: deterministic
          critical: true
""",
                encoding="utf-8",
            )
            suite_before = suite.read_bytes()

            report = target_check_report(target, suite_paths=[suite])

            self.assertEqual(report["status"], "pass", report["errors"])
            self.assertEqual(report["suites"][0]["path"], str(suite.resolve()))
            self.assertEqual(suite.read_bytes(), suite_before)

    def test_portable_workspace_keeps_outputs_outside_the_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "inputs with spaces" / "技能" / "portable-demo"
            suite = root / "suite 路径"
            artifacts = root / "results output"
            write_skill(target)
            write_harbor_suite(suite)
            before = sha256_tree(target)

            workspace, name = materialize_workspace(target, suite, artifacts)

            self.assertEqual(name, "portable-demo")
            self.assertTrue((workspace / name / "SKILL.md").is_file())
            self.assertTrue((workspace / "evals" / name / "harbor" / "job.yaml").is_file())
            self.assertTrue((workspace / "evaluate-skills" / "scripts" / "evaluate.py").is_file())
            self.assertFalse((workspace / "evaluate-skills" / "tests").exists())
            self.assertEqual(sha256_tree(target), before)
            self.assertFalse((target / "artifacts").exists())

    def test_portable_workspace_rejects_artifacts_inside_the_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "portable-demo"
            suite = root / "suite"
            write_skill(target)
            write_harbor_suite(suite)

            with self.assertRaisesRegex(ValueError, "must not contain each other"):
                materialize_workspace(target, suite, target / "artifacts")

    def test_portable_workspace_rejects_symlinks_in_the_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "portable-demo"
            suite = root / "suite"
            artifacts = root / "results"
            write_skill(target)
            write_harbor_suite(suite)
            linked = target / "references" / "outside.md"
            linked.parent.mkdir()
            outside = root / "outside.md"
            outside.write_text("outside\n", encoding="utf-8")
            try:
                linked.symlink_to(outside)
            except OSError as exc:
                self.skipTest(f"symlinks unavailable: {exc}")

            with self.assertRaisesRegex(ValueError, "unsupported symlinks"):
                materialize_workspace(target, suite, artifacts)

            self.assertFalse((artifacts / "workspace").exists())

    def test_materialization_failure_removes_the_partial_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "portable-demo"
            duplicate = root / "duplicate"
            suite = root / "suite"
            artifacts = root / "results"
            write_skill(target)
            write_skill(duplicate)
            write_harbor_suite(suite)

            with self.assertRaisesRegex(ValueError, "duplicate skill name"):
                materialize_workspace(
                    target,
                    suite,
                    artifacts,
                    adjacent_skill_paths=[duplicate],
                )

            self.assertFalse((artifacts / "workspace").exists())
            self.assertEqual(list(artifacts.iterdir()), [])

    def test_portable_run_requires_explicit_suite_and_artifact_paths(self) -> None:
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            parse_args(["run", "--skill-path", "/tmp/demo"])

    def test_portable_behavior_receipt_names_original_target_and_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "inputs" / "portable-demo"
            suite = root / "suite"
            artifacts = root / "results"
            write_skill(target)
            write_harbor_suite(suite)
            args = argparse.Namespace(
                skill_path=target,
                suite_path=suite,
                artifact_dir=artifacts,
                adjacent_skill_path=[],
                allow_llm=False,
                full=False,
                harbor_command="harbor",
                process_timeout=10.0,
                case_id=["routes-demo"],
                json=False,
                repo_root=root,
                skill=None,
            )

            with patch("harbor_behavior.validate_harbor_tasks", return_value=[]):
                report = behavior_report(args)

            self.assertEqual(report["errors"][0]["code"], "harbor.authorization_required")
            self.assertEqual(report["target"]["path"], str(target.resolve()))
            self.assertEqual(report["suite"]["path"], str(suite.resolve()))
            self.assertIn("workspace_root", report)
            self.assertNotIn("repo_root", report)


if __name__ == "__main__":
    unittest.main()
