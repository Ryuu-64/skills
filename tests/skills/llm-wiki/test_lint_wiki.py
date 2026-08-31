from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "llm-wiki" / "scripts" / "lint_wiki.py"


class LintWikiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        for directory in ("logs", "wiki", "references"):
            (self.root / directory).mkdir()
        (self.root / "AGENTS.md").write_text(
            textwrap.dedent(
                """
                ---
                type: Agent Instructions
                title: Agent instructions
                description: Instructions for the knowledge repository.
                ---
                # Agent instructions
                """
            ).lstrip(),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def write(self, relative_path: str, content: str) -> Path:
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")
        return path

    def run_lint(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["LLM_WIKI_ROOT"] = str(self.root)
        return subprocess.run(
            (sys.executable, str(SCRIPT), *arguments),
            cwd=self.root,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def json_result(self, *arguments: str) -> tuple[subprocess.CompletedProcess[str], dict]:
        result = self.run_lint(*arguments, "--json")
        return result, json.loads(result.stdout)

    def test_valid_minimal_page_passes(self) -> None:
        self.write(
            "wiki/Valid.md",
            """
            ---
            type: Concept
            title: Valid
            description: A valid page.
            ---
            # Valid
            """,
        )

        result, report = self.json_result()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(set(report["summary"]), {"errors", "warnings", "issues"})

    def test_wikilink_resolves_to_references_page(self) -> None:
        self.write(
            "references/Reference.md",
            """
            ---
            type: Research Note
            title: Reference
            description: A reference concept.
            ---
            # Reference
            """,
        )
        self.write(
            "wiki/Consumer.md",
            """
            ---
            type: Concept
            title: Consumer
            description: A page that uses a reference concept.
            ---
            # Consumer

            See [[Reference]].
            """,
        )

        result, report = self.json_result()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["summary"]["errors"], 0)

    def test_legacy_sources_page_is_not_a_wikilink_target(self) -> None:
        self.write(
            "sources/Legacy.md",
            """
            ---
            type: Research Note
            title: Legacy
            description: A page outside the supported concept directories.
            ---
            # Legacy
            """,
        )
        self.write(
            "wiki/Consumer.md",
            """
            ---
            type: Concept
            title: Consumer
            description: A page that links to an unsupported legacy location.
            ---
            # Consumer

            See [[Legacy]].
            """,
        )

        result, report = self.json_result()

        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                item["severity"] == "error" and item.get("target") == "Legacy"
                for item in report["issues"]
            )
        )

    def test_duplicate_keys_are_errors_at_any_depth(self) -> None:
        self.write(
            "wiki/Duplicate.md",
            """
            ---
            type: Concept
            title: Duplicate
            description: Duplicate nested key.
            generated:
              by: process:research
              by: process:writer
              at: 2026-08-16T12:00:00Z
            ---
            # Duplicate
            """,
        )

        result, report = self.json_result()

        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            any(
                item["severity"] == "error" and "duplicate key" in item["message"]
                for item in report["issues"]
            )
        )
        for item in report["issues"]:
            self.assertNotIn("code", item)
            self.assertNotIn("layer", item)
            self.assertNotIn("autofixable", item)

    def test_status_sources_and_event_fields_are_validated(self) -> None:
        self.write(
            "references/Invalid.md",
            """
            ---
            type: Research Note
            title: Invalid
            description: Invalid structured metadata.
            status: reviewed
            sources:
              - title: Missing resource
            verified:
              - by: alice
                at: 2026-08-16
            ---
            # Invalid
            """,
        )

        result, report = self.json_result()
        error_targets = {
            item.get("target")
            for item in report["issues"]
            if item["severity"] == "error"
        }

        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            {
                "status",
                "sources[0].resource",
                "verified[0].by",
                "verified[0].at",
            }
            <= error_targets
        )

    def test_generated_mapping_and_verified_list_are_accepted(self) -> None:
        self.write(
            "wiki/Events.md",
            """
            ---
            type: Concept
            title: Events
            description: Valid history event shapes.
            generated:
              by: openai/gpt-5
              at: 2026-08-16T12:00:00Z
            verified:
              - by: human:reviewer-1
                at: 2026-08-16T13:00:00+08:00
            ---
            # Events
            """,
        )

        result, report = self.json_result()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["summary"]["errors"], 0)

    def test_generated_list_and_bare_verified_mapping_are_rejected(self) -> None:
        self.write(
            "wiki/InvalidEvents.md",
            """
            ---
            type: Concept
            title: Invalid events
            description: Event containers use obsolete shapes.
            generated:
              - by: openai/gpt-5
                at: 2026-08-16T12:00:00Z
            verified:
              by: human:reviewer-1
              at: 2026-08-16T13:00:00+08:00
            ---
            # Invalid events
            """,
        )

        result, report = self.json_result()
        errors = {
            item.get("target"): item["message"]
            for item in report["issues"]
            if item["severity"] == "error"
        }

        self.assertEqual(result.returncode, 1)
        self.assertIn("mapping with by and at", errors["generated"])
        self.assertIn("nonempty list of mappings", errors["verified"])

    def test_reserved_index_and_log_are_excluded(self) -> None:
        self.write("wiki/nested/index.md", "# Nested index\n")
        self.write("logs/2026/log.md", "# Log\n")

        result, report = self.json_result()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        reserved = {"wiki/nested/index.md", "logs/2026/log.md"}
        self.assertFalse(any(item["file"] in reserved for item in report["issues"]))


if __name__ == "__main__":
    unittest.main()
