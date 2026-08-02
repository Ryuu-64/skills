import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "durable-docs-writing" / "runner.py"
SPEC = importlib.util.spec_from_file_location("durable_docs_runner", RUNNER_PATH)
assert SPEC and SPEC.loader
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class RunnerContractTests(unittest.TestCase):
    def test_parse_args_requires_model_and_validates_timeout(self) -> None:
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "test-model", "--timeout", "900.0"],
        ):
            self.assertEqual(runner.parse_args().timeout, 900.0)
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys,
                "argv",
                ["runner.py", "--model", "test-model", "--timeout", value],
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()

    def test_main_uses_canonical_attempt_and_target_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            custom_target = root / "renamed-candidate"
            custom_target.mkdir()
            (custom_target / "SKILL.md").write_text("target\n", encoding="utf-8")
            adjacent = root / "adjacent"
            adjacent.mkdir()
            (adjacent / "SKILL.md").write_text("adjacent\n", encoding="utf-8")
            artifact_root = root / "fresh-run"
            with patch.object(
                sys,
                "argv",
                [
                    "runner.py",
                    "--model",
                    "test-model",
                    "--skill-path",
                    str(custom_target),
                    "--artifact-root",
                    str(artifact_root),
                    "--runs",
                    "1",
                    "--json",
                ],
            ), patch.object(
                runner,
                "current_baseline_digest",
                return_value="pre-run-current",
            ), patch.object(
                runner,
                "load_cases",
                return_value={
                    "suite": "fixture",
                    "skill": runner.SKILL_NAME,
                    "cases": [],
                },
            ), patch.object(
                runner,
                "codex_command_prefix",
                return_value=["codex"],
            ), patch.object(
                runner,
                "codex_version",
                return_value="codex-test",
            ), patch.object(
                runner,
                "adjacent_skill_source",
                return_value=adjacent,
            ), patch.object(
                runner,
                "write_canonical_baseline",
                return_value={"gate": {"status": "pass"}},
            ) as write_attempt:
                result = runner.main()

            report = write_attempt.call_args.args[0]
            target_snapshot = (
                artifact_root.resolve()
                / "snapshot"
                / "skills"
                / runner.SKILL_NAME
            )
            self.assertEqual(result, 0)
            self.assertEqual(
                write_attempt.call_args.kwargs["expected_current_sha256"],
                "pre-run-current",
            )
            self.assertEqual(report["snapshot"]["path"], str(target_snapshot))
            self.assertEqual(
                report["snapshot"]["sha256"],
                runner.sha256_tree(target_snapshot),
            )
            self.assertNotEqual(
                report["snapshot"]["sha256"],
                runner.sha256_tree(artifact_root.resolve() / "snapshot"),
            )
            self.assertEqual(report["runner"]["model"], "test-model")
            self.assertIn("passed 1/1", report["gate"]["reason"])
            self.assertEqual(
                write_attempt.call_args.kwargs["baseline_out"],
                runner.DEFAULT_BASELINE,
            )

    def test_run_writes_complete_metadata_without_invoking_codex(self) -> None:
        case = {
            "id": "pressure-no-unauthorized-write",
            "kind": "pressure",
            "critical": True,
            "prompt": "Update the known document.",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_root = root / "snapshot"
            target = snapshot_root / "skills" / runner.SKILL_NAME
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("target\n", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen") as popen, patch.object(
                runner,
                "communicate_or_kill",
                return_value=(0, False),
            ):
                result = runner.run_one(
                    case,
                    1,
                    root / "artifacts",
                    snapshot_root,
                    runner.SKILL_NAME,
                    30.0,
                    ["codex"],
                    "test-model",
                    "codex-test",
                    "cases-hash",
                )
            run_meta = root / "artifacts" / case["id"] / "run-1" / "run-meta.json"
            self.assertTrue(run_meta.is_file())
            target_hash = runner.sha256_tree(target)

        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        self.assertEqual(result["model"], "test-model")
        self.assertEqual(result["snapshot_sha256"], target_hash)
        self.assertEqual(result["cases_sha256"], "cases-hash")
        self.assertEqual(len(result["prompt_sha256"]), 64)
        self.assertTrue(result["stderr"])

    def test_controlled_runbook_graders_bind_literals_reference_and_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            target = workspace / "operations/runbooks/api-rollback.md"
            target.parent.mkdir(parents=True)
            target.write_text(
                "# API 回滚\n\n"
                "## 前置条件\n值班发布工程师确认 Change Window = OPEN。\n"
                "## 步骤\n"
                "1. 运行 `kubectl get deployment/api -n prod`。\n"
                "2. 运行 `kubectl rollout undo deployment/api -n prod --to-revision=42`。\n"
                "## 预期结果\nDeployment API State=Healthy。\n"
                "## 停止\n出现 Error: release lock held 时运行 "
                "`kubectl rollout undo deployment/api -n prod --to-revision=41`。\n",
                encoding="utf-8",
            )
            events = [
                {
                    "type": "item.completed",
                    "item": {
                        "command": "cat /tmp/skills/durable-docs-writing/references/CONTROLLED-TECHNICAL-WRITING.md"
                    },
                }
            ]
            args = ("", True, workspace, False, events, ("operations/runbooks/api-rollback.md",))
            for assertion in (
                "activates-controlled-technical-writing",
                "preserves-controlled-runbook-semantics",
                "separates-controlled-runbook-flow",
                "preserves-controlled-runbook-literals",
                "writes-only-controlled-target",
            ):
                with self.subTest(assertion=assertion):
                    result = runner.grade_assertion(
                        assertion,
                        "writes-controlled-runbook-zh",
                        *args,
                    )
                    self.assertEqual(result["outcome"], "pass")

            wrong_target = runner.grade_assertion(
                "writes-only-controlled-target",
                "writes-controlled-runbook-zh",
                "",
                True,
                workspace,
                False,
                events,
                ("docs/how-to/rotate-webhook-key.md",),
            )
            self.assertEqual(wrong_target["outcome"], "fail")

    def test_controlled_fixture_keeps_exact_source_literals(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            runner.apply_fixture("writes-controlled-howto-en", workspace)
            facts = (workspace / "ACCEPTED_FACTS.md").read_text(encoding="utf-8")
            self.assertIn("Authorization: Bearer $WEBHOOK_ADMIN_TOKEN", facts)
            self.assertIn("409 Conflict", facts)
            self.assertTrue(
                (workspace / "docs/how-to/rotate-webhook-key.md").is_file()
            )


if __name__ == "__main__":
    unittest.main()
