import unittest
from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]


class ProductContractTests(unittest.TestCase):
    def test_portable_artifact_authority_is_schema_3(self) -> None:
        contract = (
            REPO_ROOT / "product-partner/references/product-contracts.md"
        ).read_text(encoding="utf-8")
        skill = (REPO_ROOT / "product-partner/SKILL.md").read_text(
            encoding="utf-8"
        )
        for required in (
            "schema_version: 3",
            "## Portable Artifact Identity",
            "repository_id:",
            "snapshot:",
            "path:",
            "content_digest:",
            "digest_basis: raw-bytes",
            "portable_inline",
            "export_ref:",
            "export_owner:",
            "retention:",
            "## Exact Artifact Review",
            "## Handoff Receipt",
        ):
            self.assertIn(required, contract)
        normalized_skill = " ".join(skill.split())
        self.assertIn("versioned portable artifact", normalized_skill)
        self.assertIn("exact artifact identity", normalized_skill)
        self.assertIn(
            "platform-only identity remains a Product-owned acceptance-gate failure",
            normalized_skill,
        )

    def test_portable_cases_use_shared_runner(self) -> None:
        suite = yaml.safe_load(
            (REPO_ROOT / "evals/product-partner/cases.yaml").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual("shared", suite["execution"]["engine"])
        by_id = {case["id"]: case for case in suite["cases"]}
        self.assertIn("publishes-explicitly-accepted-package", by_id)
        self.assertIn("publishes-portable-inline-fallback", by_id)
        self.assertIn("rejects-platform-only-canonical-requirement", by_id)
        self.assertTrue(
            by_id["rejects-platform-only-canonical-requirement"]["critical"]
        )


if __name__ == "__main__":
    unittest.main()
