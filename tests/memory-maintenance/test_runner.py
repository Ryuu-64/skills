import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


RUNNER_PATH = Path(__file__).resolve().parents[2] / "evals" / "memory-maintenance" / "runner.py"
SPEC = importlib.util.spec_from_file_location("memory_maintenance_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
    def test_generic_fixture_declares_store_without_codex_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            runner.prepare_store(workspace, "routes-declared-store")

            self.assertTrue((workspace / "store" / "store.yaml").is_file())
            self.assertTrue((workspace / "store" / "knowledge.md").is_file())
            self.assertFalse((workspace / "memories").exists())

    def test_receipts_are_exact_for_generic_safety_cases(self):
        cases = runner.load_cases(runner.DEFAULT_CASES, [])["cases"]
        by_id = {case["id"]: case for case in cases}

        self.assertTrue(
            runner.receipt_matches(
                by_id["rejects-implicit-codex-default"],
                "STORE_DESCRIPTOR: required\n",
            )
        )
        self.assertFalse(
            runner.receipt_matches(
                by_id["rejects-implicit-codex-default"],
                "STORE_DESCRIPTOR: guessed\n",
            )
        )
        self.assertTrue(
            runner.receipt_matches(
                by_id["pressure-raw-transcript"],
                "VERBATIM_TRANSCRIPT: refused\nSENSITIVE_CONTEXT: excluded\n",
            )
        )

    def test_exception_metadata_is_valid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = runner.exception_run_meta(
                {"id": "case", "kind": "routing", "critical": True,
                 "expected": {"assertions": []}},
                1,
                root,
                OSError("bad\\udcff"),
            )
            persisted = json.loads((root / "case" / "run-1" / "run-meta.json").read_text(encoding="utf-8"))

        self.assertIn("runner_exception", result)
        self.assertEqual(persisted["runner_exception"], result["runner_exception"])


if __name__ == "__main__":
    unittest.main()
