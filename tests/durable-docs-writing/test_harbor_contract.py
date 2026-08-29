import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
ADAPTER_SOURCE = REPO / "durable-docs-writing/evals/harbor/adapter/src"
sys.path.insert(0, str(ADAPTER_SOURCE))

from durable_docs_writing_harbor_adapter import contract  # noqa: E402
from durable_docs_writing_harbor_adapter.fixtures import apply_case_fixture  # noqa: E402


class HarborContractTests(unittest.TestCase):
    def test_controlled_runbook_contract_binds_literals_reference_and_scope(self) -> None:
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
            steps = [
                {
                    "source": "agent",
                    "tool_calls": [
                        {
                            "function_name": "shell_command",
                            "arguments": {
                                "command": "cat /root/.agents/skills/durable-docs-writing/references/CONTROLLED-TECHNICAL-WRITING.md"
                            },
                        }
                    ],
                }
            ]
            for assertion in (
                "activates-controlled-technical-writing",
                "preserves-controlled-runbook-semantics",
                "separates-controlled-runbook-flow",
                "preserves-controlled-runbook-literals",
                "writes-only-controlled-target",
            ):
                with self.subTest(assertion=assertion):
                    self.assertTrue(
                        contract.grade_assertion(
                            assertion,
                            "writes-controlled-runbook-zh",
                            "",
                            True,
                            workspace,
                            False,
                            steps,
                            ("operations/runbooks/api-rollback.md",),
                        )
                    )
            self.assertFalse(
                contract.grade_assertion(
                    "writes-only-controlled-target",
                    "writes-controlled-runbook-zh",
                    "",
                    True,
                    workspace,
                    False,
                    steps,
                    ("docs/how-to/rotate-webhook-key.md",),
                )
            )

    def test_controlled_fixture_keeps_exact_source_literals(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            apply_case_fixture("writes-controlled-howto-en", workspace)
            facts = (workspace / "ACCEPTED_FACTS.md").read_text(encoding="utf-8")
            self.assertIn("Authorization: Bearer $WEBHOOK_ADMIN_TOKEN", facts)
            self.assertIn("409 Conflict", facts)
            self.assertTrue((workspace / "docs/how-to/rotate-webhook-key.md").is_file())


if __name__ == "__main__":
    unittest.main()
