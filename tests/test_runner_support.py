import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill-writing" / "scripts"))
import runner_support  # noqa: E402


class RunnerSupportTests(unittest.TestCase):
    def test_remove_rebuildable_tree_retries_transient_windows_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "home"
            target.mkdir()
            with patch.object(
                runner_support.shutil,
                "rmtree",
                side_effect=[PermissionError("locked"), None],
            ) as remove, patch.object(runner_support.time, "sleep") as pause:
                removed = runner_support.remove_rebuildable_tree(target, attempts=2)

        self.assertTrue(removed)
        self.assertEqual(remove.call_count, 2)
        pause.assert_called_once()

    def test_sha256_tree_uses_canonical_posix_relative_path_order(self):
        posix_root = PurePosixPath("/repo/snapshot")
        windows_root = PureWindowsPath("C:/repo/snapshot")
        names = (
            "agents/openai.yaml",
            "SKILL.md",
            "fixtures/path with spaces/Unicode-路径.txt",
        )
        posix_keys = sorted(
            (posix_root / name).relative_to(posix_root).as_posix() for name in names
        )
        windows_keys = sorted(
            (windows_root / PureWindowsPath(name.replace("/", "\\")))
            .relative_to(windows_root)
            .as_posix()
            for name in names
        )
        self.assertEqual(posix_keys, windows_keys)

        with tempfile.TemporaryDirectory(prefix="runner hash 空格 ") as tmp:
            root = Path(tmp)
            (root / "agents").mkdir()
            (root / "fixtures" / "path with spaces").mkdir(parents=True)
            (root / "SKILL.md").write_bytes(b"skill\n")
            (root / "agents" / "openai.yaml").write_bytes(b"interface: true\n")
            (root / "fixtures" / "path with spaces" / "Unicode-路径.txt").write_bytes(
                "portable\n".encode("utf-8")
            )
            digest = hashlib.sha256()
            for relative_path, content_sha256 in sorted(
                (
                    path.relative_to(root).as_posix(),
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                )
                for path in root.rglob("*")
                if path.is_file()
            ):
                digest.update(relative_path.encode("utf-8"))
                digest.update(b"\0")
                digest.update(content_sha256.encode("ascii"))
                digest.update(b"\0")

            self.assertEqual(
                digest.hexdigest(),
                "5f942d47b8a1210310078cc911351c63cf2a0bf752a4acfad26cb759a80d2e61",
            )
            self.assertEqual(runner_support.sha256_tree(root), digest.hexdigest())

    def test_sha256_tree_preserves_file_content_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "payload.txt"
            payload.write_bytes(b"line one\nline two\n")
            lf_hash = runner_support.sha256_tree(root)
            payload.write_bytes(b"line one\r\nline two\r\n")

            self.assertNotEqual(runner_support.sha256_tree(root), lf_hash)

    def test_sha256_tree_ignores_only_exact_cache_path_segments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legitimate = root / "not__pycache__data" / "probe.txt"
            legitimate.parent.mkdir()
            legitimate.write_text("before\n", encoding="utf-8")
            before = runner_support.sha256_tree(root)
            legitimate.write_text("after\n", encoding="utf-8")

            self.assertNotEqual(runner_support.sha256_tree(root), before)

            ignored = root / "__pycache__" / "probe.pyc"
            ignored.parent.mkdir()
            stable = runner_support.sha256_tree(root)
            ignored.write_bytes(b"ignored")
            self.assertEqual(runner_support.sha256_tree(root), stable)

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

    def test_codex_prefix_resolves_default_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / ("codex.exe" if os.name == "nt" else "codex")
            executable.write_text("", encoding="utf-8")
            args = SimpleNamespace(codex_npx_version=None, codex_command=None, codex="codex")

            with patch.object(runner_support.shutil, "which", return_value=str(executable)):
                command = runner_support.codex_command_prefix(args)

            self.assertEqual(command, [str(executable)])

    def test_adapter_request_grader_inherits_target_configuration(self):
        args = SimpleNamespace(
            codex="target-codex",
            codex_command="target-codex --profile target",
            codex_npx_version=None,
            grader_codex=None,
            grader_codex_command=None,
            grader_codex_npx_version=None,
        )

        self.assertEqual(
            runner_support.adapter_request(args, grader=True),
            runner_support.adapter_request(args),
        )

    def test_adapter_request_uses_explicit_grader_command(self):
        args = SimpleNamespace(
            codex="target-codex",
            codex_command="target-codex --profile target",
            codex_npx_version=None,
            grader_codex=None,
            grader_codex_command="grader-codex --profile judge",
            grader_codex_npx_version=None,
        )

        request = runner_support.adapter_request(args, grader=True)

        self.assertEqual(request["codex"], "target-codex")
        self.assertEqual(request["codex_command"], "grader-codex --profile judge")

    def test_validate_adapter_request_rejects_missing_and_conflicting_fields(self):
        with self.assertRaisesRegex(ValueError, "missing required field"):
            runner_support.validate_adapter_request({"codex": "codex"})
        with self.assertRaisesRegex(ValueError, "cannot set both"):
            runner_support.validate_adapter_request(
                {
                    "codex": "codex",
                    "codex_command": "codex --profile target",
                    "codex_npx_version": "0.145.0",
                }
            )

    def test_adapter_identity_uses_request_command(self):
        adapter = {
            "codex": "codex",
            "codex_command": f'"{sys.executable}" -c "pass"',
            "codex_npx_version": None,
        }

        identity = runner_support.adapter_identity(adapter)

        self.assertIn("command", identity)
        self.assertIn("files", identity)

    def test_contains_path_matches_windows_and_posix_slashes(self):
        text = r"C:\Users\me\.codex\skills\diagnose\SKILL.md"

        self.assertTrue(runner_support.contains_path(text, ("/skills/diagnose/SKILL.md",)))
        self.assertTrue(runner_support.contains_path("/tmp/x/skills/diagnose/SKILL.md", (r"\skills\diagnose\SKILL.md",)))

    def test_contains_path_matches_json_escaped_windows_slashes(self):
        text = r"C:\\Users\\me\\AppData\\Local\\Temp\\run\\home\\skills\\goal-framer\\SKILL.md"

        self.assertTrue(runner_support.contains_path(text, ("/skills/goal-framer/SKILL.md",)))

    def test_skill_activation_instruction_is_host_neutral(self):
        instruction = runner_support.skill_activation_instruction("delivery-partner")

        self.assertIn("host's read-only skill-loading capability", instruction)
        for platform_command in ("cat ", "/bin/zsh", "Get-Content", "cmd.exe"):
            self.assertNotIn(platform_command, instruction)

    def test_preloaded_skill_context_needs_no_platform_command(self):
        context = runner_support.preloaded_skill_context(
            "delivery-partner",
            "Skill body.\n",
        )

        self.assertIn("already loaded", context)
        self.assertIn("Skill body.", context)
        self.assertIn("do not load or reread it with any tool", context)
        for platform_command in ("cat ", "/bin/zsh", "Get-Content", "cmd.exe"):
            self.assertNotIn(platform_command, context)

    def test_preloaded_skill_context_rejects_blank_content(self):
        with self.assertRaisesRegex(ValueError, "SKILL.md is empty"):
            runner_support.preloaded_skill_context("delivery-partner", " \n")

    def test_read_required_text_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blank = root / "blank.md"
            blank.write_text("\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "required file is empty"):
                runner_support.read_required_text(blank)
            with self.assertRaisesRegex(ValueError, "cannot read required"):
                runner_support.read_required_text(root / "missing.md")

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

    def test_case_result_non_critical_uses_two_thirds_pass_rate(self):
        case = {"critical": False}
        def run_row(passed: bool) -> dict:
            return {
                "activation": "pass",
                "assertions": [
                    {"critical": False, "outcome": "pass" if passed else "fail"}
                ],
            }

        four_runs_two_passes = [
            run_row(True), run_row(True), run_row(False), run_row(False),
        ]
        four_runs_three_passes = [
            run_row(True), run_row(True), run_row(True), run_row(False),
        ]

        # ceil(2 * 4 / 3) = 3 passes required for a non-critical case.
        self.assertEqual(
            runner_support.case_result(case, four_runs_two_passes, expected_runs=4),
            "fail",
        )
        self.assertEqual(
            runner_support.case_result(case, four_runs_three_passes, expected_runs=4),
            "pass",
        )

    def test_run_staged_uses_seeded_case_rounds_without_duplicate_case_runs(self):
        cases = [
            {"id": "alpha", "critical": False},
            {"id": "beta", "critical": False},
            {"id": "gamma", "critical": False},
        ]

        def execute(case, run_number):
            return {
                "case": case["id"],
                "run": run_number,
                "activation": "pass",
                "assertions": [{"critical": False, "outcome": "pass"}],
            }

        first, first_receipt = runner_support.run_staged(
            cases, runs=3, jobs=3, seed=1729, execute=execute
        )
        second, second_receipt = runner_support.run_staged(
            cases, runs=3, jobs=3, seed=1729, execute=execute
        )

        self.assertEqual(first_receipt["epochs"], second_receipt["epochs"])
        self.assertEqual(first_receipt["seed"], 1729)
        self.assertEqual(len(first_receipt["epochs"]), 3)
        for epoch, scheduled in enumerate(first_receipt["epochs"], 1):
            self.assertEqual(sorted(scheduled), ["alpha", "beta", "gamma"])
            self.assertEqual(
                sorted(run["case"] for runs in first.values() for run in runs if run["epoch"] == epoch),
                ["alpha", "beta", "gamma"],
            )
        self.assertEqual(
            [[run["run"] for run in first[index]] for index in range(3)],
            [[1, 2, 3], [1, 2, 3], [1, 2, 3]],
        )
        self.assertEqual(
            [[run["run"] for run in second[index]] for index in range(3)],
            [[1, 2, 3], [1, 2, 3], [1, 2, 3]],
        )

    def test_run_staged_stops_after_normal_gate_becomes_impossible(self):
        cases = [{"id": "normal", "critical": False}]

        def execute(case, run_number):
            return {
                "case": case["id"],
                "run": run_number,
                "activation": "fail",
                "assertions": [{"critical": False, "outcome": "fail"}],
            }

        grouped, receipt = runner_support.run_staged(
            cases, runs=3, jobs=1, seed=9, execute=execute
        )

        self.assertEqual([run["run"] for run in grouped[0]], [1, 2])
        self.assertEqual(receipt["stopped_reason"], "normal_gate_impossible")
        self.assertEqual(receipt["completed_runs"], 2)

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
