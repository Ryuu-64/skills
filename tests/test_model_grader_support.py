import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import model_grader_support as grader  # noqa: E402


class ModelGraderSupportTests(unittest.TestCase):
    def test_powershell_get_content_read_activates_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "tdd" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("tdd instructions", encoding="utf-8")
            command = (
                '"C:\\WINDOWS\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" '
                f'-Command \'Get-Content -Raw "{skill.as_posix()}"\''
            )
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": command,
                    "aggregated_output": "tdd instructions",
                    "exit_code": 0,
                },
            }

            entry = grader.first_skill_read([event], installed, ("tdd",))

        self.assertEqual(entry, "tdd")

    def test_chained_read_with_skill_and_reference_activates_selected_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "example-skill" / "SKILL.md"
            reference = skill.parent / "references" / "details.md"
            reference.parent.mkdir(parents=True)
            skill.write_text("example skill instructions", encoding="utf-8")
            reference.write_text("reference details", encoding="utf-8")
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        f'/bin/zsh -lc "cat {skill} && cat {reference}"'
                    ),
                    "aggregated_output": (
                        "example skill instructions\nreference details\n"
                    ),
                    "exit_code": 0,
                },
            }

            entry = grader.first_skill_read(
                [event], installed, ("example-skill",)
            )

        self.assertEqual(entry, "example-skill")

    @staticmethod
    def _event(command: str) -> dict:
        return {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": command,
                "exit_code": 0,
            },
        }

    def test_literal_read_loop_expands_to_allowlisted_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            references = root / "skills" / "delivery-partner" / "references"
            references.mkdir(parents=True)
            allowed = {
                references / "delivery-protocol.md",
                references / "state-files.md",
            }
            for path in allowed:
                path.write_text(path.name, encoding="utf-8")
            command = (
                "/bin/zsh -lc \"for f in delivery-protocol.md state-files.md; "
                f"do echo '###' \\\"$f\\\"; sed -n '1,260p' \\\"{references}/$f\\\"; done\""
            )

            self.assertFalse(
                grader.unauthorized_local_access(
                    [self._event(command)], root, allowed
                )
            )

    def test_literal_read_loop_rejects_dynamic_or_non_read_grammar(self):
        commands = (
            '/bin/zsh -lc "for f in *.md; do cat /allowed/$f; done"',
            '/bin/zsh -lc "for f in $(find .); do cat /allowed/$f; done"',
            '/bin/zsh -lc "for f in a.md; do touch /allowed/$f; done"',
        )

        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(grader.read_only_trace_targets(command))

    def test_literal_read_loop_still_rejects_path_outside_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            allowed = root / "allowed.md"
            outside = root / "outside.md"
            allowed.write_text("allowed", encoding="utf-8")
            outside.write_text("outside", encoding="utf-8")
            command = (
                f'/bin/zsh -lc "for f in allowed.md outside.md; '
                f'do cat {root}/$f; done"'
            )

            self.assertTrue(
                grader.unauthorized_local_access(
                    [self._event(command)], root, {allowed}
                )
            )


if __name__ == "__main__":
    unittest.main()
