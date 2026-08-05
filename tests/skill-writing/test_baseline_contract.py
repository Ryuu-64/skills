from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath, PureWindowsPath


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "skill-writing" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from baseline_contract import (  # noqa: E402
    build_canonical_baseline,
    current_context,
    sha256_package,
    sha256_tree,
    validate_baseline,
)
from migrate_baselines import migrate_skill  # noqa: E402
from promote_baseline import promote_baseline  # noqa: E402


VALIDATOR = SCRIPTS / "validate_baselines.py"


def canonical_manifest_sha256(root: Path) -> str:
    digest = hashlib.sha256()
    entries = sorted(
        (
            path.relative_to(root).as_posix(),
            hashlib.sha256(path.read_bytes()).hexdigest(),
        )
        for path in root.rglob("*")
        if path.is_file()
    )
    for relative_path, content_sha256 in entries:
        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\0")
        digest.update(content_sha256.encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def write_demo_repository(root: Path) -> None:
    skill = root / "demo"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        """---
name: demo
description: Use when testing canonical baseline evidence.
metadata:
  version: "1.2.3"
  source: "test"
---

# Demo

Follow the contract.
""",
        encoding="utf-8",
    )
    eval_dir = root / "evals" / "demo"
    (eval_dir / "baselines").mkdir(parents=True)
    (eval_dir / "cases.yaml").write_text(
        """schema_version: 1
suite: demo-suite
skill: demo
visibility: hidden
cases:
  - id: routes-demo
    kind: routing
    critical: true
    prompt: Use the demo skill.
    expected:
      activation: required
      assertions:
        - id: activates-demo
          statement: Demo activates.
          grader: deterministic
          critical: true
  - id: formats-demo
    kind: behavior
    critical: false
    prompt: Format the demo result.
    expected:
      activation: required
      assertions:
        - id: formats-output
          statement: Output follows the format.
          grader: model
          critical: false
""",
        encoding="utf-8",
    )


def raw_pass_report() -> dict:
    return {
        "schema_version": 1,
        "suite": "demo-suite",
        "skill": "demo",
        "snapshot": {
            "skill_md_sha256": "",
        },
        "runner": {
            "command": "codex exec --ephemeral --json",
            "runs_per_case": 1,
            "model": "test-model",
        },
        "cases": [
            {
                "id": "routes-demo",
                "kind": "routing",
                "critical": True,
                "result": "pass",
                "runs": [
                    {
                        "run": run,
                        "activation": "pass",
                        "assertions": [
                            {
                                "id": "activates-demo",
                                "critical": True,
                                "outcome": "pass",
                            }
                        ],
                    }
                    for run in range(1, 2)
                ],
            },
            {
                "id": "formats-demo",
                "kind": "behavior",
                "critical": False,
                "result": "pass",
                "runs": [
                    {
                        "run": run,
                        "activation": "pass",
                        "assertions": [
                            {
                                "id": "formats-output",
                                "critical": False,
                                "outcome": "pass",
                            }
                        ],
                    }
                    for run in range(1, 2)
                ],
            },
        ],
        "gate": {"status": "pass", "reason": "all selected cases passed"},
    }


class BaselineContractTests(unittest.TestCase):
    def test_hashed_repository_text_types_are_pinned_to_lf(self) -> None:
        rules = {
            line.strip()
            for line in (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        required = {
            f"*.{extension} text eol=lf"
            for extension in (
                "go",
                "js",
                "json",
                "md",
                "ps1",
                "py",
                "sh",
                "ts",
                "txt",
                "yaml",
                "yml",
            )
        }

        self.assertTrue(required <= rules, sorted(required - rules))
        self.assertNotIn("* text", rules)
        self.assertNotIn("* text=auto", rules)

    def test_package_and_tree_hash_use_canonical_posix_relative_path_order(self) -> None:
        posix_root = PurePosixPath("/repo/skill")
        windows_root = PureWindowsPath("C:/repo/skill")
        relative_names = (
            "agents/openai.yaml",
            "SKILL.md",
            "references/path with spaces/Unicode-路径.md",
        )
        posix_paths = [posix_root / name for name in relative_names]
        windows_paths = [
            windows_root / PureWindowsPath(name.replace("/", "\\"))
            for name in relative_names
        ]
        posix_keys = sorted(
            path.relative_to(posix_root).as_posix() for path in posix_paths
        )
        windows_keys = sorted(
            path.relative_to(windows_root).as_posix() for path in windows_paths
        )
        self.assertEqual(posix_keys, windows_keys)
        self.assertEqual(
            [path.relative_to(posix_root).as_posix() for path in sorted(posix_paths)],
            posix_keys,
        )
        self.assertNotEqual(
            [
                path.relative_to(windows_root).as_posix()
                for path in sorted(windows_paths)
            ],
            windows_keys,
        )
        self.assertEqual(
            posix_keys,
            [
                "SKILL.md",
                "agents/openai.yaml",
                "references/path with spaces/Unicode-路径.md",
            ],
        )

        with tempfile.TemporaryDirectory(prefix="hash path 空格 ") as tmp:
            root = Path(tmp)
            (root / "agents").mkdir()
            (root / "references" / "path with spaces").mkdir(parents=True)
            (root / "SKILL.md").write_bytes(b"skill\n")
            (root / "agents" / "openai.yaml").write_bytes(b"interface: true\n")
            (root / "references" / "path with spaces" / "Unicode-路径.md").write_bytes(
                "portable\n".encode("utf-8")
            )

            expected = canonical_manifest_sha256(root)

            self.assertEqual(
                expected,
                "96fb00424b3a7e848e290a6b02c446cd2aaa8a4e6e87e99817fb429f3c5bb015",
            )
            self.assertEqual(sha256_package(root), expected)
            self.assertEqual(sha256_tree(root), expected)

    def test_package_hash_preserves_file_content_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "SKILL.md"
            skill.write_bytes(b"line one\nline two\n")
            lf_hash = sha256_package(root)
            skill.write_bytes(b"line one\r\nline two\r\n")

            self.assertNotEqual(sha256_package(root), lf_hash)

    def test_shared_suite_binds_baseline_to_central_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            cases = root / "evals" / "demo" / "cases.yaml"
            cases.write_text(
                cases.read_text(encoding="utf-8").replace(
                    "visibility: hidden\n",
                    "visibility: hidden\nexecution:\n  engine: shared\n"
                    "  profile: isolated-skill-routing\n  adjacent_skills: []\n",
                ),
                encoding="utf-8",
            )
            runner = root / "skill-writing" / "scripts" / "run_skill_eval.py"
            runner.parent.mkdir(parents=True)
            runner.write_text("# shared runner\n", encoding="utf-8")
            expected_runner_sha256 = hashlib.sha256(runner.read_bytes()).hexdigest()

            context = current_context(root, "demo")

        self.assertEqual(context.runner_sha256, expected_runner_sha256)

    def make_baseline(self, root: Path) -> tuple[dict, object]:
        write_demo_repository(root)
        context = current_context(root, "demo")
        report = raw_pass_report()
        report["snapshot"]["skill_md_sha256"] = context.skill_sha256
        report["snapshot"]["package_sha256"] = context.package_sha256
        report["snapshot"]["cases_sha256"] = context.cases_sha256
        baseline = build_canonical_baseline(
            report,
            context=context,
            artifact_root=root / "evals" / "demo" / "artifacts" / "run-123",
            scope="full",
            run_id="run-123",
        )
        return baseline, context

    def test_fresh_full_report_builds_an_accepted_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            baseline, context = self.make_baseline(Path(tmp))

        self.assertEqual(baseline["acceptance"], "accepted")
        self.assertEqual(baseline["gate"]["status"], "pass")
        self.assertEqual(baseline["current"]["case_count"], 2)
        self.assertEqual(baseline["results"]["cases"][0]["runs"]["pass"], 1)
        self.assertEqual(validate_baseline(baseline, context=context), [])

    def test_multi_run_full_report_cannot_be_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            context = current_context(root, "demo")
            report = raw_pass_report()
            report["runner"]["runs_per_case"] = 2
            for case in report["cases"]:
                case["runs"] = case["runs"] * 2
            report["snapshot"].update(
                {
                    "skill_md_sha256": context.skill_sha256,
                    "package_sha256": context.package_sha256,
                    "cases_sha256": context.cases_sha256,
                }
            )
            baseline = build_canonical_baseline(
                report,
                context=context,
                artifact_root=root / "evals" / "demo" / "artifacts" / "probe",
                scope="full",
                run_id="probe",
            )

        self.assertEqual(baseline["acceptance"], "candidate")
        self.assertEqual(baseline["gate"]["status"], "blocked")
        self.assertIn(
            "acceptance requires exactly 1 run per case",
            baseline["gate"]["blockers"],
        )

    def test_canonical_baseline_preserves_optional_support_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            context = current_context(root, "demo")
            report = raw_pass_report()
            report["snapshot"].update({
                "skill_md_sha256": context.skill_sha256,
                "package_sha256": context.package_sha256,
                "cases_sha256": context.cases_sha256,
            })
            report["runner"]["model_grader_support_sha256"] = "a" * 64
            report["runner"]["runner_support_sha256"] = "b" * 64
            report["runner"]["grader_model"] = "grader-model"
            report["runner"]["grader_calibration_sha256"] = "c" * 64
            baseline = build_canonical_baseline(
                report, context=context,
                artifact_root=root / "evals/demo/artifacts/run", scope="full", run_id="run",
            )
        self.assertEqual(baseline["runner"]["model_grader_support_sha256"], "a" * 64)
        self.assertEqual(baseline["runner"]["runner_support_sha256"], "b" * 64)
        self.assertEqual(baseline["runner"]["grader_model"], "grader-model")
        self.assertEqual(baseline["runner"]["grader_calibration_sha256"], "c" * 64)
        self.assertEqual(validate_baseline(baseline, context=context), [])

    def test_canonical_baseline_binds_fixture_and_runner_identity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            eval_root = root / "evals/demo"
            (eval_root / "runner.py").write_text("# runner\n", encoding="utf-8")
            (eval_root / "fixtures").mkdir()
            (eval_root / "fixtures/input.txt").write_text("fixture\n", encoding="utf-8")
            context = current_context(root, "demo")
            report = raw_pass_report()
            report["snapshot"].update({
                "skill_md_sha256": context.skill_sha256,
                "package_sha256": context.package_sha256,
                "cases_sha256": context.cases_sha256,
                "fixtures_sha256": context.fixtures_sha256,
            })
            report["runner"]["source_sha256"] = context.runner_sha256
            baseline = build_canonical_baseline(
                report, context=context,
                artifact_root=eval_root / "artifacts/run", scope="full", run_id="run",
            )
            self.assertEqual(baseline["evidence"]["fixtures_sha256"], context.fixtures_sha256)
            self.assertEqual(baseline["evidence"]["runner_sha256"], context.runner_sha256)
            self.assertEqual(baseline["acceptance"], "accepted")
            self.assertEqual(validate_baseline(baseline, context=context), [])

            report["snapshot"]["fixtures_sha256"] = "0" * 64
            report["runner"]["source_sha256"] = "1" * 64
            drifted = build_canonical_baseline(
                report, context=context,
                artifact_root=eval_root / "artifacts/run-2", scope="full", run_id="run-2",
            )
        self.assertEqual(drifted["acceptance"], "candidate")
        self.assertIn("run fixtures snapshot does not match the current fixtures", drifted["gate"]["blockers"])
        self.assertIn("run runner source does not match the current runner", drifted["gate"]["blockers"])

    def test_unknown_keys_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            baseline, context = self.make_baseline(Path(tmp))
            baseline["surprise"] = True
            errors = validate_baseline(baseline, context=context)

        self.assertIn("baseline.unknown_key", {error["code"] for error in errors})

    def test_accepted_baseline_rejects_stale_evidence_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            baseline, context = self.make_baseline(Path(tmp))
            baseline["evidence"]["skill_sha256"] = "0" * 64
            errors = validate_baseline(baseline, context=context)

        codes = {error["code"] for error in errors}
        self.assertIn("baseline.acceptance.stale", codes)

    def test_critical_unknown_blocks_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            baseline, context = self.make_baseline(Path(tmp))
            case = baseline["results"]["cases"][0]
            case["result"] = "unknown"
            case["runs"] = {"total": 1, "pass": 0, "fail": 0, "unknown": 1}
            case["assertions"][0] = {
                "id": "activates-demo",
                "critical": True,
                "pass": 0,
                "fail": 0,
                "unknown": 1,
            }
            errors = validate_baseline(baseline, context=context)

        codes = {error["code"] for error in errors}
        self.assertIn("baseline.acceptance.critical_case", codes)
        self.assertIn("baseline.acceptance.critical_assertion", codes)

    def test_absolute_artifact_locations_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            baseline, context = self.make_baseline(Path(tmp))
            baseline["artifacts"]["location"] = "/tmp/demo-run"
            errors = validate_baseline(baseline, context=context)

        self.assertIn(
            "baseline.artifacts.absolute",
            {error["code"] for error in errors},
        )

    def test_targeted_pass_is_candidate_not_current_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            context = current_context(root, "demo")
            report = raw_pass_report()
            report["snapshot"]["skill_md_sha256"] = context.skill_sha256
            report["snapshot"]["package_sha256"] = context.package_sha256
            report["snapshot"]["cases_sha256"] = context.cases_sha256
            report["cases"] = report["cases"][:1]
            baseline = build_canonical_baseline(
                report,
                context=context,
                artifact_root=root / "artifacts" / "targeted",
                scope="targeted",
                run_id="targeted",
            )

        self.assertEqual(baseline["acceptance"], "candidate")
        self.assertEqual(baseline["gate"]["status"], "blocked")
        self.assertIn("targeted run cannot replace the full current baseline", baseline["gate"]["blockers"])

    def test_one_run_targeted_pass_preserves_observed_case_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            context = current_context(root, "demo")
            report = raw_pass_report()
            report["runner"]["runs_per_case"] = 1
            report["snapshot"].update(
                {
                    "skill_md_sha256": context.skill_sha256,
                    "package_sha256": context.package_sha256,
                    "cases_sha256": context.cases_sha256,
                }
            )
            report["cases"] = report["cases"][:1]
            report["cases"][0]["runs"] = report["cases"][0]["runs"][:1]
            baseline = build_canonical_baseline(
                report,
                context=context,
                artifact_root=root / "evals" / "demo" / "artifacts" / "targeted-one",
                scope="targeted",
                run_id="targeted-one",
            )

        self.assertEqual(baseline["results"]["cases"][0]["result"], "pass")
        self.assertEqual(baseline["acceptance"], "candidate")
        self.assertEqual(baseline["gate"]["status"], "blocked")
        self.assertIn(
            "targeted run cannot replace the full current baseline",
            baseline["gate"]["blockers"],
        )
        self.assertNotIn(
            "one or more current cases did not satisfy the gate",
            baseline["gate"]["blockers"],
        )

    def test_mapping_assertions_and_skill_sha_snapshot_are_normalized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            context = current_context(root, "demo")
            report = raw_pass_report()
            report["snapshot"] = {
                "skill_sha256": context.skill_sha256,
                "package_sha256": context.package_sha256,
                "cases_sha256": context.cases_sha256,
            }
            for case in report["cases"]:
                for run in case["runs"]:
                    run["assertions"] = {
                        assertion["id"]: assertion["outcome"]
                        for assertion in run["assertions"]
                    }
            baseline = build_canonical_baseline(
                report,
                context=context,
                artifact_root=root / "evals" / "demo" / "artifacts" / "mapping-run",
                scope="full",
                run_id="mapping-run",
            )

        self.assertEqual(baseline["acceptance"], "accepted")
        self.assertTrue(
            all(case["result"] == "pass" for case in baseline["results"]["cases"])
        )

    def test_cli_validates_every_canonical_current_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline, _ = self.make_baseline(root)
            baseline_path = root / "evals" / "demo" / "baselines" / "current.yaml"
            import yaml

            baseline_path.write_text(
                yaml.safe_dump(baseline, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR),
                    "--repo-root",
                    str(root),
                    "--all",
                    "--json",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["summary"]["baselines"], 1)

    def test_missing_package_and_cases_evidence_cannot_be_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            context = current_context(root, "demo")
            report = raw_pass_report()
            report["snapshot"]["skill_md_sha256"] = context.skill_sha256
            baseline = build_canonical_baseline(
                report,
                context=context,
                artifact_root=root / "evals" / "demo" / "artifacts" / "old-run",
                scope="full",
                run_id="old-run",
            )

        self.assertEqual(baseline["acceptance"], "candidate")
        self.assertIsNone(baseline["evidence"]["package_sha256"])
        self.assertIsNone(baseline["evidence"]["cases_sha256"])
        self.assertIn(
            "run package snapshot does not match the current package",
            baseline["gate"]["blockers"],
        )

    def test_cli_reports_missing_current_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            result = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR),
                    "--repo-root",
                    str(root),
                    "--all",
                    "--json",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertIn(
            "baseline.current_missing",
            {error["code"] for error in report["errors"]},
        )

    def test_legacy_pass_migrates_to_candidate_without_upgrading_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)
            baseline_dir = root / "evals" / "demo" / "baselines"
            (baseline_dir / "old-pass.yaml").write_text(
                """schema_version: 1
skill: demo
snapshot:
  skill_md_sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
cases:
  - id: routes-demo
    result: pass
    runs: 3
gate: pass
""",
                encoding="utf-8",
            )

            current = migrate_skill(root, "demo", move_legacy=True)

        self.assertEqual(current["acceptance"], "candidate")
        self.assertEqual(current["gate"]["status"], "blocked")
        self.assertTrue(current["legacy_source"].endswith("legacy/old-pass.yaml"))
        self.assertIn(
            "legacy evidence is not promoted without canonical current proof",
            current["gate"]["blockers"],
        )

    def test_skill_without_legacy_evidence_gets_explicit_none_record(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo_repository(root)

            current = migrate_skill(root, "demo", move_legacy=True)

        self.assertEqual(current["acceptance"], "none")
        self.assertEqual(current["results"]["cases"][0]["result"], "not_run")
        self.assertIn(
            "no accepted behavior baseline exists",
            current["gate"]["blockers"],
        )

    def test_promotion_replaces_current_only_with_accepted_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline, _ = self.make_baseline(root)
            baseline_dir = root / "evals" / "demo" / "baselines"
            import yaml

            latest = baseline_dir / "latest-attempt.yaml"
            latest.write_text(
                yaml.safe_dump(baseline, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )

            promoted = promote_baseline(root, "demo", source=latest)

            self.assertEqual(promoted["acceptance"], "accepted")
            self.assertTrue((baseline_dir / "current.yaml").is_file())

    def test_promotion_refuses_candidate_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline, _ = self.make_baseline(root)
            baseline["acceptance"] = "candidate"
            baseline["gate"] = {
                "status": "blocked",
                "blockers": ["targeted run cannot replace the full current baseline"],
            }
            baseline_dir = root / "evals" / "demo" / "baselines"
            import yaml

            latest = baseline_dir / "latest-attempt.yaml"
            latest.write_text(
                yaml.safe_dump(baseline, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "not accepted"):
                promote_baseline(root, "demo", source=latest)

            self.assertFalse((baseline_dir / "current.yaml").exists())


if __name__ == "__main__":
    unittest.main()
