import os
import subprocess
import sys
import tempfile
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

    def test_contains_path_matches_json_escaped_windows_slashes(self):
        text = r"C:\\Users\\me\\AppData\\Local\\Temp\\run\\home\\skills\\goal-framer\\SKILL.md"

        self.assertTrue(runner_support.contains_path(text, ("/skills/goal-framer/SKILL.md",)))

    def test_copy_snapshot_ignores_eval_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            destination = root / "destination"
            (source / "baselines").mkdir(parents=True)
            (source / "SKILL.md").write_text("skill\n", encoding="utf-8")
            (source / "baselines" / "latest.yaml").write_text("baseline\n", encoding="utf-8")

            runner_support.copy_snapshot(source, destination)

            self.assertTrue((destination / "SKILL.md").exists())
            self.assertFalse((destination / "baselines").exists())

    def test_load_cases_filters_selected_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.yaml"
            path.write_text(
                "suite: demo\nskill: demo\ncases:\n"
                "  - id: keep\n    kind: routing\n"
                "  - id: skip\n    kind: routing\n",
                encoding="utf-8",
            )

            suite = runner_support.load_cases(path, ["keep"])

            self.assertEqual([case["id"] for case in suite["cases"]], ["keep"])

    def test_parse_jsonl_reports_invalid_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.jsonl"
            path.write_text('{"ok": true}\nnot-json\n', encoding="utf-8")

            events, error = runner_support.parse_jsonl(path)

            self.assertEqual(events, [{"ok": True}])
            self.assertIn("invalid JSONL", error)

    def test_case_result_fails_when_no_runs_exist(self):
        case = {"critical": True}

        self.assertEqual(runner_support.case_result(case, []), "fail")

    def test_case_result_uses_all_assertions_when_none_are_critical(self):
        case = {"critical": False}
        runs = [
            {
                "activation": "pass",
                "assertions": [
                    {"critical": False, "outcome": "pass"},
                ],
            }
        ]

        self.assertEqual(runner_support.case_result(case, runs), "pass")

    def test_canonical_baseline_path_is_shared_by_runners(self):
        root = Path("/repo")

        self.assertEqual(
            runner_support.canonical_baseline_path(root, "demo"),
            root / "evals" / "demo" / "baselines" / "latest-attempt.yaml",
        )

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
