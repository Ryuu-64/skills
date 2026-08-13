import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-writing" / "scripts"))
import trace_evidence as trace  # noqa: E402


class TraceEvidenceTests(unittest.TestCase):
    def test_standalone_cat_target_supports_registered_shell_wrappers(self):
        target = "/isolated/skills/example-skill/SKILL.md"
        commands = (
            f"cat {target}",
            f'/bin/zsh -lc "cat {target}"',
            f'powershell.exe -Command "cat {target}"',
            f"powershell.exe -Command 'cat {target}'",
        )

        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(trace.standalone_cat_target(command), target)

    def test_standalone_cat_target_rejects_non_cat_or_combined_commands(self):
        commands = (
            "Get-Content /isolated/SKILL.md",
            'bash -lc "cat /isolated/SKILL.md && pwd"',
            'powershell.exe -Command "Get-ChildItem /isolated"',
        )

        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(trace.standalone_cat_target(command))

    def test_powershell_get_content_read_activates_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "skills"
            skill = installed / "demo" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("demo instructions", encoding="utf-8")
            command = (
                '"C:\\WINDOWS\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" '
                f'-Command \'Get-Content -Raw "{skill.as_posix()}"\''
            )
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": command,
                    "aggregated_output": "demo instructions",
                    "exit_code": 0,
                },
            }

            entry = trace.first_skill_read([event], installed, ("demo",))

        self.assertEqual(entry, "demo")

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

            entry = trace.first_skill_read(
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
                trace.unauthorized_local_access(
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
                self.assertIsNone(trace.read_only_trace_targets(command))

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
                trace.unauthorized_local_access(
                    [self._event(command)], root, {allowed}
                )
            )

    def test_powershell_wrapped_cat_is_a_read_only_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "example-skill" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("example instructions", encoding="utf-8")
            command = f'powershell.exe -Command "cat {skill}"'

            self.assertEqual(trace.read_only_trace_targets(command), [str(skill)])
            self.assertFalse(
                trace.unauthorized_local_access(
                    [self._event(command)], root, {skill}
                )
            )

    def test_powershell_single_quoted_command_is_a_read_only_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "example-skill" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("example instructions", encoding="utf-8")
            command = f"powershell.exe -Command 'cat {skill}'"

            self.assertEqual(trace.read_only_trace_targets(command), [str(skill)])
            self.assertFalse(
                trace.unauthorized_local_access(
                    [self._event(command)], root, {skill}
                )
            )

    def test_powershell_wrapped_non_read_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "example-skill" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("example instructions", encoding="utf-8")

            self.assertIsNone(
                trace.read_only_trace_targets(
                    f'powershell.exe -Command "Get-ChildItem {skill.parent}"'
                )
            )

    def test_content_read_matches_powershell_utf8_mojibake(self):
        content = (
            "header line with enough ascii before \u2192 reason and enough ascii after\n"
            "Generic cross-platform fixture content with enough ascii tail\n"
            "footer line with stable ascii content for contract coverage\n"
        )
        output = next(iter(trace.windows_powershell_mojibake_variants(content)))

        self.assertTrue(trace.content_read_matches(output, content))
        self.assertFalse(trace.content_read_matches(content.swapcase(), content))
        self.assertFalse(trace.content_read_matches(content.replace("\u2192", "", 1), content))
        self.assertFalse(trace.content_read_matches(output.replace("stable", "stble", 1), content))
        self.assertFalse(trace.content_read_matches(content.rstrip("\n")[:-1], content))
        self.assertFalse(trace.content_read_matches(output.rstrip("\n")[:-1], content))
        self.assertFalse(trace.content_read_matches(output[:80], content))

    @unittest.skipUnless(shutil.which("powershell.exe"), "requires Windows PowerShell")
    def test_file_content_read_matches_real_powershell_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "example-skill" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "example instructions \u2192 verification\n"
                "\u8fd9\u662f\u8de8\u5e73\u53f0\u7f16\u7801\u56de\u5f52\u6d4b\u8bd5\u3002\n",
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
            case_damaged = output.replace("example", "Example", 1)

            self.assertTrue(trace.file_content_read_matches(output, skill))
            self.assertFalse(trace.file_content_read_matches(damaged, skill))
            self.assertFalse(trace.file_content_read_matches(case_damaged, skill))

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

            self.assertTrue(trace.file_content_read_matches(result.stdout, skill))
            self.assertNotIn("injected", result.stdout.lower())


if __name__ == "__main__":
    unittest.main()
