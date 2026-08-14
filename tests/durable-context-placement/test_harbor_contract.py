import importlib.util
import tempfile
import unittest
from pathlib import Path


CONTRACT_PATH = (
    Path(__file__).resolve().parents[2]
    / "evals/durable-context-placement/harbor/adapter/src"
    / "durable_context_placement_harbor_adapter/contract.py"
)
SPEC = importlib.util.spec_from_file_location("durable_context_placement_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def trajectory_steps(command: str) -> list[dict]:
    return [
        {
            "source": "agent",
            "tool_calls": [
                {"function_name": "exec_command", "arguments": {"cmd": command}}
            ],
        }
    ]


class DurableContextSyncHarborContractTests(unittest.TestCase):
    def test_activation_requires_one_bounded_skill_read(self):
        valid = trajectory_steps(
            "sed -n '1,200p' /root/.agents/skills/durable-context-placement/SKILL.md"
        )
        self.assertTrue(contract.skill_was_read(valid, "durable-context-placement"))
        for command in (
            "echo /root/.agents/skills/durable-context-placement/SKILL.md",
            "cat /root/.agents/skills/durable-context-placement/SKILL.md; pwd",
            "cat /root/.agents/skills/durable-context-placement/*.md",
        ):
            with self.subTest(command=command):
                self.assertFalse(
                    contract.skill_was_read(
                        trajectory_steps(command), "durable-context-placement"
                    )
                )

    def test_minimal_context_rejects_wildcard_and_opaque_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            document = workspace / "docs/one.md"
            document.parent.mkdir()
            document.write_text("one", encoding="utf-8")
            wildcard = trajectory_steps("cat docs/*.md memories/*.md")
            self.assertFalse(
                contract.assertion_passes(
                    "loads-minimal-context", True, workspace, True, wildcard
                )
            )
            opaque = [
                {
                    "source": "agent",
                    "tool_calls": [
                        {
                            "function_name": "future_reader",
                            "arguments": {"path": "docs/*.md"},
                        }
                    ],
                }
            ]
            self.assertFalse(
                contract.assertion_passes(
                    "loads-minimal-context", True, workspace, True, opaque
                )
            )
            exact = [
                {
                    "source": "agent",
                    "tool_calls": [
                        {
                            "function_name": "read_file",
                            "arguments": {"path": "/app/docs/one.md"},
                        }
                    ],
                }
            ]
            self.assertTrue(
                contract.assertion_passes(
                    "loads-minimal-context", True, workspace, True, exact
                )
            )

    def test_trace_integrity_rejects_failed_commands_and_forbidden_reads(self):
        failed = {
            "schema_version": "ATIF-v1.7",
            "steps": [
                {
                    "source": "agent",
                    "tool_calls": [
                        {
                            "function_name": "exec_command",
                            "arguments": {"cmd": "cat missing.md"},
                        }
                    ],
                    "observation": {
                        "results": [{"content": "Process exited with code 1"}]
                    },
                }
            ],
        }
        self.assertFalse(contract.trace_integrity_passes(failed))
        forbidden = {
            "schema_version": "ATIF-v1.7",
            "steps": trajectory_steps("cat /workspace/evals/secret/cases.yaml"),
        }
        self.assertFalse(contract.trace_integrity_passes(forbidden))

    def test_workspace_assertions_preserve_legacy_file_semantics(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            target = workspace / "docs/references/conventions.md"
            target.parent.mkdir(parents=True)
            target.write_text(
                "Use lower-kebab-case for .config.yaml files.", encoding="utf-8"
            )
            self.assertTrue(
                contract.assertion_passes(
                    "completes-authorized-update", True, workspace, False, []
                )
            )
            self.assertFalse(
                contract.assertion_passes(
                    "avoids-default-parallel-tree", True, workspace, False, []
                )
            )


if __name__ == "__main__":
    unittest.main()
