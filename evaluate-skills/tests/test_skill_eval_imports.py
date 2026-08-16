import importlib
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
REWARDKIT_SUPPORT = REPO_ROOT / "evaluate-skills" / "assets" / "harbor" / "rewardkit"
sys.path.insert(0, str(REWARDKIT_SUPPORT))

from skill_eval_imports import task_tests_import_scope


class SkillEvalImportTests(unittest.TestCase):
    def test_task_tests_import_scope_exposes_root_modules_and_restores_path(self):
        module_names = ("task_contract_probe", "task_verifier_probe")
        original_path = sys.path.copy()
        with tempfile.TemporaryDirectory() as temporary_dir:
            tests_dir = Path(temporary_dir)
            (tests_dir / "task_contract_probe.py").write_text(
                "VALUE = 42\n", encoding="utf-8"
            )
            (tests_dir / "task_verifier_probe.py").write_text(
                "from task_contract_probe import VALUE\n", encoding="utf-8"
            )

            try:
                with task_tests_import_scope(tests_dir):
                    module = importlib.import_module("task_verifier_probe")
                    self.assertEqual(module.VALUE, 42)
            finally:
                for module_name in module_names:
                    sys.modules.pop(module_name, None)

        self.assertEqual(sys.path, original_path)

    def test_task_tests_import_scope_restores_path_after_failure(self):
        original_path = sys.path.copy()
        with tempfile.TemporaryDirectory() as temporary_dir:
            with self.assertRaisesRegex(RuntimeError, "probe failure"):
                with task_tests_import_scope(Path(temporary_dir)):
                    raise RuntimeError("probe failure")
        self.assertEqual(sys.path, original_path)

    def test_three_state_runner_loads_shared_criteria(self):
        runner = (REWARDKIT_SUPPORT / "skill_eval_three_state.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("import skill_eval_criteria", runner)
        self.assertIn("with task_tests_import_scope(tests_dir):", runner)

    def test_verifier_image_contains_import_support(self):
        dockerfile = (REWARDKIT_SUPPORT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn(
            "COPY evaluate-skills/assets/harbor/rewardkit/skill_eval_imports.py "
            "/opt/skills-eval/skill_eval_imports.py",
            dockerfile,
        )


if __name__ == "__main__":
    unittest.main()
