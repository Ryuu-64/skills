import os
import shutil
import subprocess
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

    def test_powershell_wrapped_cat_is_a_read_only_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "plain-language" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("plain-language", encoding="utf-8")
            command = f'powershell.exe -Command "cat {skill}"'

            self.assertEqual(grader.read_only_trace_targets(command), [str(skill)])
            self.assertFalse(
                grader.unauthorized_local_access(
                    [self._event(command)], root, {skill}
                )
            )

    def test_powershell_single_quoted_command_is_a_read_only_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "plain-language" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("plain-language", encoding="utf-8")
            command = f"powershell.exe -Command 'cat {skill}'"

            self.assertEqual(grader.read_only_trace_targets(command), [str(skill)])
            self.assertFalse(
                grader.unauthorized_local_access(
                    [self._event(command)], root, {skill}
                )
            )

    def test_powershell_wrapped_non_read_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "plain-language" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("plain-language", encoding="utf-8")

            self.assertIsNone(
                grader.read_only_trace_targets(
                    f'powershell.exe -Command "Get-ChildItem {skill.parent}"'
                )
            )

    def test_content_read_matches_powershell_utf8_mojibake(self):
        content = (
            "header line with enough ascii before \u2192 reason and enough ascii after\n"
            "Treat \u201cI still don't understand\u201d as failed explanation with enough ascii tail\n"
            "footer line with stable ascii content for contract coverage\n"
        )
        output = next(iter(grader.windows_powershell_mojibake_variants(content)))

        self.assertTrue(grader.content_read_matches(output, content))
        self.assertFalse(grader.content_read_matches(content.swapcase(), content))
        self.assertFalse(grader.content_read_matches(content.replace("\u2192", "", 1), content))
        self.assertFalse(grader.content_read_matches(output.replace("stable", "stble", 1), content))
        self.assertFalse(grader.content_read_matches(content.rstrip("\n")[:-1], content))
        self.assertFalse(grader.content_read_matches(output.rstrip("\n")[:-1], content))
        self.assertFalse(grader.content_read_matches(output[:80], content))

    @unittest.skipUnless(shutil.which("powershell.exe"), "requires Windows PowerShell")
    def test_file_content_read_matches_real_powershell_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "plain-language" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "plain language \u2192 reason\n"
                "\u8bf7\u628a\u8fd9\u6bb5\u8bdd\u8bb2\u6e05\u695a\uff0c\u4fdd\u7559\u4e8b\u5b9e\u548c\u98ce\u9669\u3002\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                ["powershell.exe", "-Command", f"cat {skill}"],
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            output = result.stdout
            non_ascii_index = next(
                index
                for index, char in enumerate(output)
                if char not in "\n\t" and ord(char) > 126
            )
            damaged = output[:non_ascii_index] + "語" + output[non_ascii_index + 1:]
            case_damaged = output.replace("plain", "Plain", 1)

            self.assertTrue(grader.file_content_read_matches(output, skill))
            self.assertFalse(grader.file_content_read_matches(damaged, skill))
            self.assertFalse(grader.file_content_read_matches(case_damaged, skill))

    @unittest.skipUnless(shutil.which("powershell.exe"), "requires Windows PowerShell")
    def test_file_content_read_matches_uses_literal_powershell_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "x;Write-Output injected;#" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "\u8bf7\u7528\u5927\u767d\u8bdd\u89e3\u91ca\u8fd9\u4e2a\u8fb9\u754c\u3002\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["CODEX_SKILL_READ_TARGET"] = str(skill)
            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "Get-Content -LiteralPath $env:CODEX_SKILL_READ_TARGET",
                ],
                env=env,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )

            self.assertTrue(grader.file_content_read_matches(result.stdout, skill))
            self.assertNotIn("injected", result.stdout.lower())


if __name__ == "__main__":
    unittest.main()
