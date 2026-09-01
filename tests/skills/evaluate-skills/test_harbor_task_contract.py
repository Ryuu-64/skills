import importlib.util
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[3]
CASE_SOURCES = ROOT / "evals" / "harbor" / "cases"
SHARED = ROOT / "evals" / "harbor" / "shared"
HARBOR_CONFIGS = ROOT / "configs" / "harbor"
EXPECTED_TASK_COUNT = 268
EXPECTED_PROFILES = {
    "rewardkit": 66,
    "rewardkit-codex": 58,
    "rewardkit-codex-bare": 6,
    "three-state": 60,
    "three-state-codex": 78,
}
EVALUATION_ONLY_FILENAMES = {
    "case.yaml",
    "judge.toml",
    "reward.toml",
    "task.toml",
}

SPEC = importlib.util.spec_from_file_location(
    "harbor_materializer", ROOT / "evals" / "harbor" / "materialize.py"
)
assert SPEC and SPEC.loader
materializer = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = materializer
SPEC.loader.exec_module(materializer)


class HarborTaskContractTests(unittest.TestCase):
    def test_case_sources_are_compact_and_complete(self):
        task_dirs = sorted(path.parent for path in CASE_SOURCES.glob("*/*/task.toml"))
        self.assertEqual(len(task_dirs), EXPECTED_TASK_COUNT)
        task_names = []
        profiles = {name: 0 for name in EXPECTED_PROFILES}

        for task in task_dirs:
            with self.subTest(task=task.relative_to(CASE_SOURCES).as_posix()):
                for relative in (
                    "instruction.md",
                    "environment",
                    "tests",
                    "task.toml",
                ):
                    self.assertTrue((task / relative).exists(), relative)
                for generated in (
                    "tests/Dockerfile",
                    "tests/test.sh",
                    "tests/skill_eval_criteria.py.inc",
                    "tests/skill_eval_imports.py.inc",
                    "tests/skill_eval_three_state.py.inc",
                ):
                    self.assertFalse((task / generated).exists(), generated)

                config = tomllib.loads((task / "task.toml").read_text())
                self.assertEqual(config["schema_version"], "1.4")
                task_name = config["task"]["name"]
                self.assertTrue(task_name.startswith("skills/"))
                task_names.append(task_name)
                profile = materializer.profile_for(task)[0]
                profiles[profile] += 1
        self.assertEqual(len(task_names), len(set(task_names)))
        self.assertEqual(profiles, EXPECTED_PROFILES)

    def test_materializer_reconstructs_native_harbor_tasks(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "datasets"
            profiles = materializer.materialize(output)
            task_dirs = sorted(path.parent for path in output.glob("*/*/task.toml"))

            self.assertEqual(len(task_dirs), EXPECTED_TASK_COUNT)
            self.assertEqual(profiles, EXPECTED_PROFILES)
            first_build = {
                path.relative_to(output): path.read_bytes()
                for path in output.rglob("*")
                if path.is_file()
            }
            for task in task_dirs:
                with self.subTest(task=task.relative_to(output).as_posix()):
                    for relative in (
                        "instruction.md",
                        "environment",
                        "tests",
                        "tests/Dockerfile",
                        "tests/test.sh",
                    ):
                        self.assertTrue((task / relative).exists(), relative)
                    self.assertFalse((task / "case.toml").exists())

            materializer.materialize(output, overwrite=True)
            second_build = {
                path.relative_to(output): path.read_bytes()
                for path in output.rglob("*")
                if path.is_file()
            }
            self.assertEqual(second_build, first_build)

    def test_shared_verifier_has_one_source_copy(self):
        self.assertEqual(list(CASE_SOURCES.rglob("*.inc")), [])
        self.assertEqual(
            sorted(path.name for path in (SHARED / "verifier").glob("*.py")),
            [
                "skill_eval_criteria.py",
                "skill_eval_imports.py",
                "skill_eval_three_state.py",
            ],
        )

    def test_materializer_refuses_to_overwrite_source_tree(self):
        source_dataset = CASE_SOURCES / "research"
        with self.assertRaisesRegex(ValueError, "unsafe output directory"):
            materializer.materialize(source_dataset, overwrite=True)
        self.assertTrue(source_dataset.is_dir())

    def test_job_configs_target_generated_datasets(self):
        configured = set()
        for config_path in sorted(HARBOR_CONFIGS.glob("run_*.yaml")):
            config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
            for dataset in config.get("datasets", []):
                path = dataset["path"]
                self.assertTrue(
                    path.startswith("artifacts/harbor/generated-datasets/"), path
                )
                configured.add(path.rsplit("/", 1)[-1])
        self.assertEqual(
            configured,
            {path.name for path in CASE_SOURCES.iterdir() if path.is_dir()},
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
