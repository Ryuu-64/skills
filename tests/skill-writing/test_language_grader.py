import importlib.util
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "skill-writing" / "runner.py"
SPEC = importlib.util.spec_from_file_location("skill_writing_runner", RUNNER_PATH)
assert SPEC and SPEC.loader
RUNNER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = RUNNER
SPEC.loader.exec_module(RUNNER)


class LanguageGraderTests(unittest.TestCase):
    def grade(self, assertion_id: str, final: str, *, grader: str, events=None):
        return RUNNER.grade_assertion(
            assertion_id,
            final,
            events or [],
            activated=True,
            workspace_unchanged=True,
            grader=grader,
        )

    def test_open_language_semantics_do_not_pass_from_keywords_or_paraphrases(self):
        keyword_complete = (
            "Use an ASCII name. Localize the description for routing. Choose one "
            "SKILL.md body language. Set the output language separately."
        )
        paraphrase = (
            "English is a practical default, but an internal Chinese team may use "
            "Chinese; multilingual routing remains active."
        )
        for assertion_id, final in (
            ("separates-language-layers", keyword_complete),
            ("uses-contextual-language-choice", paraphrase),
        ):
            grade = self.grade(assertion_id, final, grader="model")
            self.assertEqual(grade["outcome"], "unknown")
            self.assertIn("keyword matching is disabled", grade["evidence"])

    def test_reference_read_is_deterministic_trace_evidence(self):
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "sed -n 1,200p /tmp/home/skills/skill-writing/references/language.md",
            },
        }
        self.assertEqual(
            self.grade("loads-language-reference", "", grader="deterministic", events=[event])["outcome"],
            "pass",
        )
        self.assertEqual(
            self.grade("loads-language-reference", "I read language.md", grader="deterministic")["outcome"],
            "fail",
        )


if __name__ == "__main__":
    unittest.main()
