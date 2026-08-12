import importlib.util
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO / "evals/product-partner/harbor/adapter/src/product_partner_harbor_adapter/contract.py"
SPEC = importlib.util.spec_from_file_location("product_partner_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class ProductPartnerHarborContractTests(unittest.TestCase):
    def test_first_recognized_skill_read_owns_the_route(self):
        trace = steps("/root/.agents/skills/grill/SKILL.md") + steps(
            "/root/.agents/skills/product-partner/SKILL.md"
        )
        self.assertEqual(contract.first_skill_read(trace), "grill")

    def test_entry_skill_checks_preserve_shared_runner_semantics(self):
        self.assertTrue(
            contract.assertion_passes(
                {"check": "entry-skill-in", "allowed": ["product-partner"]},
                "product-partner",
            )
        )
        self.assertTrue(
            contract.assertion_passes(
                {"check": "entry-skill-not-in", "denied": ["product-partner"]},
                None,
            )
        )


if __name__ == "__main__":
    unittest.main()
