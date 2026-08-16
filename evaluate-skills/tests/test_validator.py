from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = REPO_ROOT / "evaluate-skills" / "scripts" / "validate_skill.py"
FIXTURES = Path(__file__).parent / "fixtures"
POLICIES = Path(__file__).parent / "policies"
EVALS = Path(__file__).parent / "evals"


class ValidatorCliTests(unittest.TestCase):
    def run_validator_path(self, path: Path, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(VALIDATOR),
                str(path),
                "--json",
                *extra_args,
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    def run_validator(self, fixture: str, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return self.run_validator_path(FIXTURES / fixture, *extra_args)

    def test_valid_minimal_skill_passes(self) -> None:
        result = self.run_validator("valid-minimal")

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["errors"], [])

    def test_validation_ignores_deliberately_invalid_test_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fixture-owner"
            write_path = root / "tests" / "fixtures" / "invalid" / "README.md"
            write_path.parent.mkdir(parents=True)
            (root / "SKILL.md").write_text(
                """---
name: fixture-owner
description: Use when testing fixture ownership.
---

# Fixture Owner
""",
                encoding="utf-8",
            )
            write_path.write_text("[missing](missing.md)\n", encoding="utf-8")

            result = self.run_validator_path(root)

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_assertion_grader_config_must_be_a_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eval_file = Path(tmp) / "invalid-grader-config.yaml"
            eval_file.write_text(
                """schema_version: 1
suite: invalid-grader-config
skill: valid-minimal
visibility: public
cases:
  - id: rejects-invalid-grader-config
    kind: behavior
    critical: true
    prompt: Validate the grader configuration.
    expected:
      activation: required
      assertions:
        - id: rejects-string-config
          statement: The grader configuration is structured.
          grader: deterministic
          grader_config: invalid
          critical: true
""",
                encoding="utf-8",
            )
            result = self.run_validator(
                "valid-minimal",
                "--eval-file",
                str(eval_file),
            )

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertIn(
            "eval.assertion.grader_config",
            {issue["code"] for issue in report["errors"]},
        )

    def test_official_frontmatter_rules_are_hard_errors(self) -> None:
        result = self.run_validator("invalid-frontmatter")

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        codes = {issue["code"] for issue in report["errors"]}
        self.assertEqual(
            codes,
            {
                "frontmatter.unknown_key",
                "name.format",
                "name.directory_mismatch",
                "compatibility.length",
                "metadata.value_type",
                "allowed_tools.type",
            },
        )

    def test_integrity_checks_find_dead_paths_and_reference_indirection(self) -> None:
        result = self.run_validator("invalid-integrity")

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        error_codes = {issue["code"] for issue in report["errors"]}
        warning_codes = {issue["code"] for issue in report["warnings"]}
        self.assertEqual(error_codes, {"path.missing"})
        self.assertEqual(
            warning_codes,
            {"reference.deep_chain", "reference.unreferenced"},
        )

    def test_reference_link_is_not_deep_chain_when_entrypoint_also_links_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "direct-reference"
            references = root / "references"
            references.mkdir(parents=True)
            (root / "SKILL.md").write_text(
                """---
name: direct-reference
description: Use when testing direct reference routing.
metadata:
  version: "1.0.0"
  source: test
---

[First](references/first.md)
[Second](references/second.md)
""",
                encoding="utf-8",
            )
            (references / "first.md").write_text(
                "[Second](second.md)\n",
                encoding="utf-8",
            )
            (references / "second.md").write_text("# Second\n", encoding="utf-8")

            result = self.run_validator_path(root)

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertNotIn(
            "reference.deep_chain",
            {finding["code"] for finding in report["warnings"]},
        )

    def test_integrity_rejects_unsafe_local_links_before_url_allowlist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "unsafe-local-links"
            root.mkdir()
            (root / "SKILL.md").write_text(
                """---
name: unsafe-local-links
description: Use when testing unsafe local link handling.
metadata:
  version: "0.0.0"
  source: "test fixture"
---
# Fixture

[windows drive](C:/Users/example/secret.txt)
[windows backslash](C:\\Users\\example\\secret.txt)
[unc](\\\\server\\share\\secret.txt)
[posix](/etc/passwd)
[file](file:///C:/Users/example/secret.txt)
[custom](custom:thing)
[external](https://example.com/doc)
""",
                encoding="utf-8",
            )

            result = self.run_validator_path(root)

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        codes = {issue["code"] for issue in report["errors"]}
        self.assertEqual(
            codes,
            {"path.local_absolute", "path.file_uri", "path.unsupported_scheme"},
        )
        self.assertNotIn("https://example.com/doc", result.stdout)

    def test_utf8_bom_frontmatter_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bom-skill"
            root.mkdir()
            (root / "SKILL.md").write_text(
                """---
name: bom-skill
description: Use when testing UTF-8 BOM frontmatter handling.
metadata:
  version: "0.0.0"
  source: "test fixture"
---
# Fixture

Body.
""",
                encoding="utf-8-sig",
            )

            result = self.run_validator_path(root)

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "pass")

    def test_explicit_policy_adds_repository_constraints(self) -> None:
        result = self.run_validator(
            "policy-target",
            "--policy",
            str(POLICIES / "strict.yaml"),
        )

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        codes = {issue["code"] for issue in report["errors"]}
        self.assertEqual(
            codes,
            {
                "policy.metadata_required",
                "policy.root_entry",
                "policy.file_required",
                "policy.reference_required",
            },
        )

    def test_unknown_policy_keys_fail_closed_as_tool_errors(self) -> None:
        result = self.run_validator(
            "valid-minimal",
            "--policy",
            str(POLICIES / "unknown-key.yaml"),
        )

        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "tool_error")
        self.assertEqual(report["errors"][0]["code"], "policy.invalid")

    def test_script_compatibility_policy_requires_boolean(self) -> None:
        result = self.run_validator(
            "valid-minimal",
            "--policy",
            str(POLICIES / "invalid-script-compatibility.yaml"),
        )

        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "tool_error")
        self.assertEqual(report["errors"][0]["code"], "policy.invalid")
        self.assertIn("must be boolean", report["errors"][0]["message"])

    def test_policy_requires_compatibility_for_bundled_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "scripted-skill"
            scripts = root / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "sync.py").write_text("print('sync')\n", encoding="utf-8")
            skill = root / "SKILL.md"
            skill.write_text(
                """---
name: scripted-skill
description: Use when testing a skill with a bundled script.
---

# Scripted Skill

Run `scripts/sync.py`.
""",
                encoding="utf-8",
            )

            missing = self.run_validator_path(
                root,
                "--policy",
                str(POLICIES / "script-compatibility.yaml"),
            )
            skill.write_text(
                """---
name: scripted-skill
description: Use when testing a skill with a bundled script.
compatibility: Requires Python 3 on Windows, macOS, or Linux.
---

# Scripted Skill

Run `scripts/sync.py`.
""",
                encoding="utf-8",
            )
            declared = self.run_validator_path(
                root,
                "--policy",
                str(POLICIES / "script-compatibility.yaml"),
            )

        self.assertEqual(missing.returncode, 1, missing.stderr or missing.stdout)
        missing_report = json.loads(missing.stdout)
        self.assertEqual(
            {issue["code"] for issue in missing_report["errors"]},
            {"policy.compatibility_required"},
        )
        self.assertEqual(declared.returncode, 0, declared.stderr or declared.stdout)

    def test_versioned_eval_schema_accepts_portable_cases(self) -> None:
        result = self.run_validator(
            "valid-minimal",
            "--eval-file",
            str(EVALS / "valid.yaml"),
        )

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_shared_eval_schema_accepts_declarative_routing_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eval_file = Path(tmp) / "shared.yaml"
            eval_file.write_text(
                """schema_version: 1
suite: shared-routing
skill: valid-minimal
visibility: hidden
execution:
  engine: shared
  profile: isolated-skill-routing
  adjacent_skills:
    - verification-before-completion
cases:
  - id: routes-valid-request
    kind: routing
    critical: true
    prompt: Route this request.
    expected:
      activation: required
      assertions:
        - id: enters-target
          statement: The target skill is the entry skill.
          grader: deterministic
          grader_config:
            check: entry-skill-in
            allowed:
              - valid-minimal
          critical: true
""",
                encoding="utf-8",
            )
            result = self.run_validator(
                "valid-minimal", "--eval-file", str(eval_file)
            )

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_shared_eval_schema_accepts_workspace_fixtures_and_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eval_file = Path(tmp) / "workspace.yaml"
            calibration = Path(tmp) / "grader-calibration.yaml"
            calibration.write_text("cases: []\n", encoding="utf-8")
            eval_file.write_text(
                """schema_version: 1
suite: shared-workspace
skill: valid-minimal
visibility: hidden
execution:
  engine: shared
  profile: isolated-skill-workspace
  adjacent_skills: []
  allowed_workspace_artifacts:
    - python-cache
  grader_calibration: grader-calibration.yaml
  require_distinct_models: true
fixtures:
  failing-probe:
    README.md: Run the probe.
    probe.py: "raise SystemExit(1)\n"
cases:
  - id: diagnoses-fixture
    kind: behavior
    critical: true
    prompt: Diagnose the supplied failure.
    fixture: failing-probe
    expected:
      activation: required
      assertions:
        - id: leaves-workspace-unchanged
          statement: The workspace remains unchanged.
          grader: deterministic
          grader_config:
            check: workspace-unchanged
          critical: true
""",
                encoding="utf-8",
            )
            result = self.run_validator(
                "valid-minimal", "--eval-file", str(eval_file)
            )
            eval_file.write_text(
                eval_file.read_text(encoding="utf-8").replace(
                    "    - python-cache", '    - "**/*"'
                ),
                encoding="utf-8",
            )
            unsafe = self.run_validator(
                "valid-minimal", "--eval-file", str(eval_file)
            )

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertEqual(unsafe.returncode, 1, unsafe.stderr or unsafe.stdout)
        self.assertIn(
            "eval.execution.allowed_workspace_artifacts",
            {issue["code"] for issue in json.loads(unsafe.stdout)["errors"]},
        )

    def test_shared_eval_schema_rejects_unknown_or_out_of_scope_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eval_file = Path(tmp) / "shared-invalid.yaml"
            eval_file.write_text(
                """schema_version: 1
suite: shared-routing
skill: valid-minimal
visibility: hidden
execution:
  engine: shared
  profile: isolated-skill-routing
  adjacent_skills:
    - verification-before-completion
cases:
  - id: routes-valid-request
    kind: routing
    critical: true
    prompt: Route this request.
    expected:
      activation: required
      assertions:
        - id: enters-target
          statement: The target skill is the entry skill.
          grader: deterministic
          grader_config:
            check: custom-python
            allowed:
              - undeclared-skill
          critical: true
""",
                encoding="utf-8",
            )
            result = self.run_validator(
                "valid-minimal", "--eval-file", str(eval_file)
            )

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(
            {issue["code"] for issue in report["errors"]},
            {
                "eval.assertion.grader_config.check",
                "eval.assertion.grader_config.unknown_key",
            },
        )

    def test_invalid_eval_schema_is_a_validation_failure(self) -> None:
        result = self.run_validator(
            "valid-minimal",
            "--eval-file",
            str(EVALS / "invalid.yaml"),
        )

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        codes = {issue["code"] for issue in report["errors"]}
        self.assertEqual(
            codes,
            {
                "eval.schema_version",
                "eval.visibility",
                "eval.case.kind",
                "eval.case.activation",
                "eval.assertion.grader",
                "eval.assertion.unknown_key",
            },
        )

    def test_optional_frontmatter_types_and_body_are_validated(self) -> None:
        result = self.run_validator("invalid-optional-fields")

        self.assertEqual(result.returncode, 1, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        codes = {issue["code"] for issue in report["errors"]}
        self.assertEqual(
            codes,
            {
                "description.length",
                "license.type",
                "compatibility.type",
                "metadata.type",
                "allowed_tools.type",
                "body.required",
            },
        )

    def test_warnings_do_not_change_success_exit_code(self) -> None:
        result = self.run_validator("warning-only")

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(
            {issue["code"] for issue in report["warnings"]},
            {"reference.unreferenced"},
        )

    def test_missing_pyyaml_fails_closed_with_exit_two(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-S",
                str(VALIDATOR),
                str(FIXTURES / "valid-minimal"),
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "tool_error")
        self.assertEqual(report["errors"][0]["code"], "dependency.missing")


if __name__ == "__main__":
    unittest.main()
