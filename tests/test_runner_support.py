import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import runner_support  # noqa: E402


class RunnerSupportTests(unittest.TestCase):
    def test_codex_npx_version_uses_platform_npx(self):
        args = SimpleNamespace(codex_npx_version="0.145.0", codex_command=None, codex="codex")

        command = runner_support.codex_command_prefix(args)

        expected_npx = "npx.cmd" if os.name == "nt" else "npx"
        self.assertEqual(command, [expected_npx, "-y", "@openai/codex@0.145.0"])

    def test_codex_command_splits_prefix(self):
        args = SimpleNamespace(
            codex_npx_version=None,
            codex_command='npx.cmd -y "@openai/codex@0.145.0"',
            codex="codex",
        )

        command = runner_support.codex_command_prefix(args)

        self.assertEqual(command, ["npx.cmd", "-y", "@openai/codex@0.145.0"])

    def test_contains_path_matches_windows_and_posix_slashes(self):
        text = r"C:\Users\me\.codex\skills\diagnose\SKILL.md"

        self.assertTrue(runner_support.contains_path(text, ("/skills/diagnose/SKILL.md",)))
        self.assertTrue(runner_support.contains_path("/tmp/x/skills/diagnose/SKILL.md", (r"\skills\diagnose\SKILL.md",)))

    def test_communicate_or_kill_reports_timeout(self):
        process = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(5)"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **runner_support.popen_start_kwargs(),
        )

        exit_code, timed_out = runner_support.communicate_or_kill(process, timeout=0.1)

        self.assertIsNone(exit_code)
        self.assertTrue(timed_out)
        self.assertIsNotNone(process.poll())


if __name__ == "__main__":
    unittest.main()
