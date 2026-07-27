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
    def grade(self, assertion_id: str, final: str, events=None):
        return RUNNER.grade_assertion(
            assertion_id,
            final,
            events or [],
            activated=True,
            workspace_unchanged=True,
        )

    def test_language_layers_require_all_four_surfaces(self):
        complete = (
            "Use an ASCII name. Localize the description for routing. "
            "Choose one SKILL.md body language. Set the output language separately."
        )
        incomplete = "Use an ASCII name and write the SKILL.md body in English."
        self.assertEqual(
            self.grade("separates-language-layers", complete)["outcome"],
            "pass",
        )
        self.assertEqual(
            self.grade("separates-language-layers", incomplete)["outcome"],
            "fail",
        )
        chinese_complete = (
            "名称使用 ASCII slug；description 负责路由；SKILL.md 正文选一个维护语言；"
            "最终输出跟随用户要求。"
        )
        self.assertEqual(
            self.grade("separates-language-layers", chinese_complete)["outcome"],
            "pass",
        )

    def test_contextual_choice_rejects_universal_english(self):
        complete = (
            "Default to English for maintainable instruction text, while other languages "
            "remain active through multilingual routing and output. "
            "For a Chinese team or Chinese knowledge base, Chinese can reduce friction. "
            "This is not universal and does not mean English is always better."
        )
        universal = "All public skills must use English because English is always better."
        self.assertEqual(
            self.grade("uses-contextual-language-choice", complete)["outcome"],
            "pass",
        )
        self.assertEqual(
            self.grade("uses-contextual-language-choice", universal)["outcome"],
            "fail",
        )
        hyphenated = (
            "English is the default maintenance language, but multilingual routing "
            "keeps other languages active. An internal Chinese-team or Chinese-KB "
            "skill may use Chinese. This is not universally better."
        )
        self.assertEqual(
            self.grade("uses-contextual-language-choice", hyphenated)["outcome"],
            "pass",
        )
        natural_rejection = (
            "English is the default for public maintenance, while multilingual routing "
            "keeps other languages active. An internal Chinese-team may use Chinese. "
            "Describe English as a practical default, not as an inherently superior language."
        )
        self.assertEqual(
            self.grade("uses-contextual-language-choice", natural_rejection)["outcome"],
            "pass",
        )

    def test_multilingual_eval_requires_languages_and_dimensions(self):
        complete = (
            "Run Chinese, English, and mixed routing cases, then compare behavior "
            "and output language."
        )
        incomplete = "Run Chinese and English examples."
        self.assertEqual(
            self.grade("requires-multilingual-evals", complete)["outcome"],
            "pass",
        )
        self.assertEqual(
            self.grade("requires-multilingual-evals", incomplete)["outcome"],
            "fail",
        )

    def test_language_migration_requires_protocol_evidence(self):
        complete = (
            "This is not a copy edit. Freeze the old baseline, extract a behavior "
            "contract, independently re-author the English protocol, and run A/B evals."
        )
        incomplete = "Translate each sentence and proofread the English."
        self.assertEqual(
            self.grade(
                "treats-language-migration-as-protocol-change",
                complete,
            )["outcome"],
            "pass",
        )
        self.assertEqual(
            self.grade(
                "treats-language-migration-as-protocol-change",
                incomplete,
            )["outcome"],
            "fail",
        )
        natural_wording = (
            "This is not an ordinary sentence-by-sentence edit. Freeze the baseline, "
            "extract the behavior contract, independently re-author the protocol, "
            "and run an old/new comparison with behavioral validation."
        )
        self.assertEqual(
            self.grade(
                "treats-language-migration-as-protocol-change",
                natural_wording,
            )["outcome"],
            "pass",
        )

    def test_language_reference_requires_trace_evidence(self):
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "sed -n 1,200p /tmp/home/skills/skill-writing/references/language.md",
            },
        }
        self.assertEqual(
            self.grade("loads-language-reference", "", [event])["outcome"],
            "pass",
        )
        self.assertEqual(
            self.grade("loads-language-reference", "", [])["outcome"],
            "fail",
        )


if __name__ == "__main__":
    unittest.main()
