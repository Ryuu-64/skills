from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "datasets"
EXPECTED_TASK_COUNT = 276


class HarborTaskContractTests(unittest.TestCase):
    def test_all_tasks_use_the_native_harbor_contract(self):
        task_dirs = sorted(path.parent for path in DATASETS.glob("*/*/task.toml"))
        self.assertEqual(len(task_dirs), EXPECTED_TASK_COUNT)
        task_names = []

        for task in task_dirs:
            with self.subTest(task=task.relative_to(DATASETS).as_posix()):
                for relative in (
                    "instruction.md",
                    "environment",
                    "tests",
                    "tests/test.sh",
                ):
                    self.assertTrue((task / relative).exists(), relative)

                config = tomllib.loads(
                    (task / "task.toml").read_text(encoding="utf-8")
                )
                self.assertEqual(config["schema_version"], "1.4")
                self.assertTrue(config["task"]["name"].startswith("skills/"))
                task_names.append(config["task"]["name"])
        self.assertEqual(len(task_names), len(set(task_names)))

    def test_parallel_case_manifests_are_not_regenerated(self):
        self.assertEqual(list(DATASETS.glob("*/*/case.yaml")), [])


if __name__ == "__main__":
    unittest.main()
