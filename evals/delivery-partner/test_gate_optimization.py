import json
from pathlib import Path
import tempfile
import unittest

from runner_support import (
    case_result,
    command_identity,
    load_impact_manifest,
    load_resumable_run,
    make_run_fingerprint,
    run_staged,
    select_cases_for_gate,
    sha256_file,
    yaml_module,
)


HERE = Path(__file__).resolve().parent


def passing_run(case_id: str, run_number: int) -> dict[str, object]:
    return {
        "case": case_id,
        "run": run_number,
        "activation": "pass",
        "assertions": [
            {
                "id": "assertion",
                "critical": True,
                "outcome": "pass",
            }
        ],
    }


def failing_run(case_id: str, run_number: int) -> dict[str, object]:
    value = passing_run(case_id, run_number)
    value["assertions"][0]["outcome"] = "fail"
    return value


class ImpactSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_impact_manifest(HERE / "impact-map.yaml")
        yaml = yaml_module()
        cls.main_suite = yaml.safe_load((HERE / "cases.yaml").read_text())
        cls.queue_suite = yaml.safe_load(
            (HERE / "work-queue-cases.yaml").read_text()
        )

    def test_manifest_covers_every_case_without_unknown_case_ids(self) -> None:
        for suite_key, suite in (
            ("main", self.main_suite),
            ("work_queue", self.queue_suite),
        ):
            actual = {case["id"] for case in suite["cases"]}
            configured = {
                case_id
                for case_ids in self.manifest["suites"][suite_key][
                    "components"
                ].values()
                for case_id in case_ids
            }
            self.assertEqual(actual, configured)
            configured_list = [
                case_id
                for case_ids in self.manifest["suites"][suite_key][
                    "components"
                ].values()
                for case_id in case_ids
            ]
            self.assertEqual(len(configured_list), len(set(configured_list)))

    def test_component_selection_adds_sentinels(self) -> None:
        selected, metadata = select_cases_for_gate(
            self.main_suite,
            manifest=self.manifest,
            suite_key="main",
            gate="targeted",
            case_ids=[],
            components=["continuation"],
            changed_paths=[],
        )

        selected_ids = {case["id"] for case in selected["cases"]}
        self.assertTrue(
            {
                "discovers-in-scope-follow-up-without-user-continue",
                "refuses-wait-with-uncovered-ready-gap",
                "waits-with-explicit-non-ready-gap-accounting",
                "does-not-expand-product-scope-for-continuation",
            }.issubset(selected_ids)
        )
        self.assertTrue(
            set(self.manifest["suites"]["main"]["sentinels"]).issubset(
                selected_ids
            )
        )
        self.assertEqual("targeted", metadata["scope"])

    def test_explicit_case_id_remains_exact_for_backward_compatibility(self) -> None:
        selected, metadata = select_cases_for_gate(
            self.main_suite,
            manifest=self.manifest,
            suite_key="main",
            gate=None,
            case_ids=["chooses-direct-for-tiny-task"],
            components=[],
            changed_paths=[],
        )

        self.assertEqual(
            ["chooses-direct-for-tiny-task"],
            [case["id"] for case in selected["cases"]],
        )
        self.assertEqual("targeted", metadata["scope"])

    def test_targeted_gate_fails_closed_for_full_trigger_path(self) -> None:
        with self.assertRaisesRegex(SystemExit, "requires the full gate"):
            select_cases_for_gate(
                self.main_suite,
                manifest=self.manifest,
                suite_key="main",
                gate="targeted",
                case_ids=[],
                components=[],
                changed_paths=["delivery-partner/SKILL.md"],
            )

    def test_unmapped_changed_path_defaults_to_full_but_explicit_targeted_stops(
        self,
    ) -> None:
        selected, metadata = select_cases_for_gate(
            self.main_suite,
            manifest=self.manifest,
            suite_key="main",
            gate=None,
            case_ids=[],
            components=[],
            changed_paths=["delivery-partner/references/new-contract.md"],
        )
        self.assertEqual(len(self.main_suite["cases"]), len(selected["cases"]))
        self.assertEqual("full", metadata["scope"])
        self.assertEqual("unmapped-path", metadata["reason"])

        with self.assertRaisesRegex(SystemExit, "not mapped"):
            select_cases_for_gate(
                self.main_suite,
                manifest=self.manifest,
                suite_key="main",
                gate="targeted",
                case_ids=[],
                components=[],
                changed_paths=["delivery-partner/references/new-contract.md"],
            )

    def test_full_gate_rejects_selectors_instead_of_ignoring_them(self) -> None:
        with self.assertRaisesRegex(SystemExit, "cannot be combined"):
            select_cases_for_gate(
                self.main_suite,
                manifest=self.manifest,
                suite_key="main",
                gate="full",
                case_ids=[],
                components=["continuation"],
                changed_paths=[],
            )


class StagedExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cases = [
            {"id": "alpha", "critical": True},
            {"id": "beta", "critical": True},
        ]

    def test_failed_critical_canary_stops_before_repeat_runs(self) -> None:
        calls: list[tuple[str, int]] = []

        def execute(case: dict[str, object], run_number: int) -> dict[str, object]:
            calls.append((str(case["id"]), run_number))
            if case["id"] == "alpha":
                return failing_run(str(case["id"]), run_number)
            return passing_run(str(case["id"]), run_number)

        grouped, summary = run_staged(
            self.cases,
            runs=3,
            jobs=2,
            execute=execute,
        )

        self.assertEqual({("alpha", 1), ("beta", 1)}, set(calls))
        self.assertTrue(summary["stopped_after_canary"])
        self.assertEqual([1], [run["run"] for run in grouped[0]])
        self.assertEqual(
            "fail",
            case_result(self.cases[0], grouped[0], expected_runs=3),
        )

    def test_passing_canaries_run_remaining_repetitions(self) -> None:
        calls: list[tuple[str, int]] = []

        def execute(case: dict[str, object], run_number: int) -> dict[str, object]:
            calls.append((str(case["id"]), run_number))
            return passing_run(str(case["id"]), run_number)

        grouped, summary = run_staged(
            self.cases,
            runs=3,
            jobs=2,
            execute=execute,
        )

        self.assertEqual(6, len(calls))
        self.assertFalse(summary["stopped_after_canary"])
        self.assertEqual([1, 2, 3], [run["run"] for run in grouped[0]])
        self.assertEqual(6, summary["completed_runs"])

    def test_progress_receives_canary_and_repeat_updates(self) -> None:
        updates: list[dict[str, object]] = []

        run_staged(
            self.cases,
            runs=2,
            jobs=1,
            execute=lambda case, run: passing_run(str(case["id"]), run),
            progress=updates.append,
        )

        self.assertEqual(4, len(updates))
        self.assertEqual("canary", updates[0]["stage"])
        self.assertEqual("repeat", updates[-1]["stage"])
        self.assertEqual(4, updates[-1]["completed_runs"])
        self.assertEqual(4, updates[-1]["total_runs"])


class ResumeFingerprintTests(unittest.TestCase):
    def test_fingerprint_is_canonical_and_sensitive_to_inputs(self) -> None:
        first = make_run_fingerprint({"case": "a", "run": 1, "hash": "one"})
        reordered = make_run_fingerprint(
            {"hash": "one", "run": 1, "case": "a"}
        )
        changed = make_run_fingerprint({"case": "a", "run": 1, "hash": "two"})

        self.assertEqual(first, reordered)
        self.assertNotEqual(first, changed)

    def test_resume_requires_exact_fingerprint_and_artifact_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run_root = Path(directory)
            trace = run_root / "trace.jsonl"
            final = run_root / "final.txt"
            stderr = run_root / "stderr.log"
            trace.write_text('{"type":"done"}\n', encoding="utf-8")
            final.write_text("done", encoding="utf-8")
            stderr.write_text("", encoding="utf-8")
            fingerprint = make_run_fingerprint({"case": "a", "run": 1})
            meta = {
                **passing_run("a", 1),
                "run_fingerprint": fingerprint,
                "trace": str(trace),
                "trace_sha256": sha256_file(trace),
                "final": str(final),
                "final_sha256": sha256_file(final),
                "stderr": str(stderr),
                "stderr_sha256": sha256_file(stderr),
            }
            (run_root / "run-meta.json").write_text(
                json.dumps(meta), encoding="utf-8"
            )

            resumed = load_resumable_run(run_root, fingerprint)
            self.assertIsNotNone(resumed)
            self.assertTrue(resumed["reused"])
            self.assertIsNone(
                load_resumable_run(
                    run_root,
                    make_run_fingerprint({"case": "a", "run": 2}),
                )
            )

            trace.write_text('{"type":"tampered"}\n', encoding="utf-8")
            self.assertIsNone(load_resumable_run(run_root, fingerprint))

    def test_command_identity_hashes_local_command_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "fake-codex"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            script = Path(directory) / "wrapper.py"
            script.write_text("print('one')\n", encoding="utf-8")

            first = command_identity([str(executable), str(script)])
            script.write_text("print('two')\n", encoding="utf-8")
            second = command_identity([str(executable), str(script)])

            self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()
