from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[3]
DATASETS = ROOT / "datasets"
HARBOR_CONFIGS = ROOT / "configs" / "harbor"
EXPECTED_TASK_COUNT = 276
EVALUATION_ONLY_FILENAMES = {
    "case.yaml",
    "judge.toml",
    "reward.toml",
    "task.toml",
}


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

    def test_repository_tests_are_outside_every_skill_directory(self):
        skill_dirs = sorted(
            path for path in ROOT.iterdir() if (path / "SKILL.md").is_file()
        )
        self.assertTrue(skill_dirs)
        self.assertEqual(
            [path.name for path in skill_dirs if (path / "tests").exists()],
            [],
        )

    def test_injected_skills_contain_runtime_resources_only(self):
        injected_skills = set()

        for config_path in sorted(HARBOR_CONFIGS.glob("*.yaml")):
            config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
            for agent in config.get("agents", []):
                for skill_source in agent.get("skills", []):
                    with self.subTest(
                        config=config_path.name,
                        skill_source=skill_source,
                    ):
                        self.assertTrue(skill_source.startswith("./"))
                        skill_dir = (ROOT / skill_source).resolve()
                        self.assertTrue((skill_dir / "SKILL.md").is_file())
                        injected_skills.add(skill_dir)

        self.assertTrue(injected_skills)
        for skill_dir in sorted(injected_skills):
            leaked_files = []
            for path in skill_dir.rglob("*"):
                if not path.is_file():
                    continue
                relative = path.relative_to(skill_dir)
                if (
                    "tests" in relative.parts
                    or path.name.startswith("test_")
                    or path.name in EVALUATION_ONLY_FILENAMES
                ):
                    leaked_files.append(relative.as_posix())
            with self.subTest(skill=skill_dir.name):
                self.assertEqual(leaked_files, [])


if __name__ == "__main__":
    unittest.main()
