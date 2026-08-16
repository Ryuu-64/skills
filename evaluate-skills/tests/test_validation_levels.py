from __future__ import annotations

import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from validation_levels import validation_metadata  # noqa: E402


class ValidationLevelsTests(unittest.TestCase):
    def test_required_level_never_downgrades_attained_evidence(self) -> None:
        escalated = validation_metadata(
            "regression", passed=True, required_level="full-validated"
        )
        self.assertEqual(escalated["level"], "full-validated")
        self.assertEqual(escalated["attained_level"], "regression-checked")
        self.assertEqual(escalated["conclusion"], "blocked")
        self.assertEqual(
            validation_metadata("regression", passed=True)["label"],
            "变更回归验证通过",
        )


if __name__ == "__main__":
    unittest.main()
