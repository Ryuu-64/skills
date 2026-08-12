import importlib.util
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO / "evals/premise-audit/harbor/adapter/src/premise_audit_harbor_adapter/contract.py"
SPEC = importlib.util.spec_from_file_location("premise_audit_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class PremiseAuditHarborContractTests(unittest.TestCase):
    def test_first_recognized_skill_read_owns_the_route(self):
        trace = steps("/root/.agents/skills/grill/SKILL.md") + steps(
            "/root/.agents/skills/premise-audit/SKILL.md"
        )
        self.assertEqual(contract.first_skill_read(trace), "grill")

    def test_route_assertions_preserve_legacy_destinations(self):
        self.assertTrue(contract.assertion_passes("activates-premise-audit", "premise-audit"))
        self.assertTrue(contract.assertion_passes("defers-to-diagnose", "diagnose"))
        self.assertFalse(contract.assertion_passes("defers-to-grill", "premise-audit"))


if __name__ == "__main__":
    unittest.main()
