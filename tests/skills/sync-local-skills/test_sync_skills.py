from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "sync-local-skills" / "scripts" / "sync_skills.py"


def load_sync_module():
    spec = importlib.util.spec_from_file_location("sync_local_skills_script", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_skill(root: Path, name: str, content: str) -> None:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Test fixture.\n---\n\n# {name}\n",
        encoding="utf-8",
    )
    (skill / "payload.txt").write_text(content, encoding="utf-8")


def tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix()):
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf-8"))
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


class SyncSkillsCliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_dry_run_classifies_state_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source skills"
            target = base / "目标 skills"
            source.mkdir()
            target.mkdir()
            write_skill(source, "synced-skill", "same")
            write_skill(source, "missing-skill", "source")
            write_skill(source, "mismatch-skill", "source")
            write_skill(target, "synced-skill", "same")
            write_skill(target, "mismatch-skill", "target")
            write_skill(target, "extra-skill", "extra")
            write_skill(target, "local-only", "preserve")
            source_before = tree_hash(source)
            target_before = tree_hash(target)

            result = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(target),
                "--all",
                "--preserve-skill",
                "local-only",
                "--json",
            )

            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "ok")
            self.assertEqual(report["mode"], "dry-run")
            actions = {
                (action["skill"], action["action"])
                for action in report["actions"]
            }
            self.assertEqual(
                actions,
                {
                    ("synced-skill", "synced"),
                    ("missing-skill", "missing"),
                    ("mismatch-skill", "mismatch"),
                    ("extra-skill", "extra"),
                    ("local-only", "preserved"),
                },
            )
            self.assertEqual(tree_hash(source), source_before)
            self.assertEqual(tree_hash(target), target_before)

    def test_selected_skill_leaves_other_target_entries_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            target = base / "target"
            source.mkdir()
            target.mkdir()
            write_skill(source, "selected-skill", "source")
            write_skill(source, "unselected-skill", "source")
            write_skill(target, "unselected-skill", "target")
            write_skill(target, "extra-skill", "target extra")

            result = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(target),
                "--skill",
                "selected-skill",
                "--apply",
                "--json",
            )

            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            self.assertEqual(
                (target / "selected-skill" / "payload.txt").read_text(encoding="utf-8"),
                "source",
            )
            self.assertEqual(
                (target / "unselected-skill" / "payload.txt").read_text(encoding="utf-8"),
                "target",
            )
            self.assertTrue((target / "extra-skill").is_dir())

    def test_apply_installs_replaces_and_archives_without_deleting_extras(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            target = base / "target"
            source.mkdir()
            target.mkdir()
            write_skill(source, "missing-skill", "source missing")
            write_skill(source, "mismatch-skill", "source current")
            write_skill(target, "mismatch-skill", "target old")
            write_skill(target, "extra-skill", "target extra")
            write_skill(target, "local-only", "preserve")
            source_before = tree_hash(source)

            result = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(target),
                "--preserve-skill",
                "local-only",
                "--apply",
                "--json",
            )

            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "ok")
            self.assertEqual(report["mode"], "apply")
            self.assertEqual(
                (target / "missing-skill" / "payload.txt").read_text(encoding="utf-8"),
                "source missing",
            )
            self.assertEqual(
                (target / "mismatch-skill" / "payload.txt").read_text(encoding="utf-8"),
                "source current",
            )
            self.assertTrue((target / "local-only" / "SKILL.md").is_file())
            self.assertFalse((target / "extra-skill").exists())
            archived = target / ".archived-source-skills"
            self.assertEqual(
                [
                    path.read_text(encoding="utf-8")
                    for path in archived.glob("*/mismatch-skill/payload.txt")
                ],
                ["target old"],
            )
            self.assertEqual(
                [
                    path.read_text(encoding="utf-8")
                    for path in archived.glob("*/extra-skill/payload.txt")
                ],
                ["target extra"],
            )
            self.assertEqual(tree_hash(source), source_before)

            verify = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(target),
                "--preserve-skill",
                "local-only",
                "--json",
            )
            self.assertEqual(verify.returncode, 0, verify.stderr or verify.stdout)
            verify_report = json.loads(verify.stdout)
            self.assertEqual(
                {
                    (action["skill"], action["action"])
                    for action in verify_report["actions"]
                },
                {
                    ("missing-skill", "synced"),
                    ("mismatch-skill", "synced"),
                    ("local-only", "preserved"),
                },
            )

    def test_promote_failure_restores_previous_target(self) -> None:
        sync_module = load_sync_module()

        class FailingPromoteOperations(sync_module.FileOperations):
            failed = False

            def replace(self, source: Path, destination: Path) -> None:
                if (
                    not self.failed
                    and source.name.startswith(".mismatch-skill.sync-")
                    and destination.name == "mismatch-skill"
                ):
                    self.failed = True
                    raise OSError("injected promote failure")
                super().replace(source, destination)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            target = base / "target"
            source.mkdir()
            target.mkdir()
            write_skill(source, "mismatch-skill", "source current")
            write_skill(target, "mismatch-skill", "target old")
            args = sync_module.parse_args(
                [
                    "--source-root",
                    str(source),
                    "--target-root",
                    str(target),
                    "--apply",
                    "--json",
                ]
            )

            with self.assertRaisesRegex(RuntimeError, "previous target was restored"):
                sync_module.build_report(args, operations=FailingPromoteOperations())

            self.assertEqual(
                (target / "mismatch-skill" / "payload.txt").read_text(encoding="utf-8"),
                "target old",
            )
            self.assertEqual(list(target.glob(".mismatch-skill.sync-*")), [])

    def test_rejects_symlinked_authoritative_skill(self) -> None:
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks are unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            target = base / "target"
            external = base / "external"
            source.mkdir()
            target.mkdir()
            external.mkdir()
            write_skill(external, "linked-skill", "outside source")
            try:
                (source / "linked-skill").symlink_to(
                    external / "linked-skill",
                    target_is_directory=True,
                )
            except OSError as exc:
                self.skipTest(f"cannot create directory symlink: {exc}")

            result = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(target),
                "--json",
            )

            self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "error")
            self.assertIn("symlinked authoritative skill", report["error"])

    def test_rejects_cross_root_case_only_name_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            target = base / "target"
            source.mkdir()
            target.mkdir()
            write_skill(source, "Case-Skill", "source")
            write_skill(target, "case-skill", "target")
            target_before = tree_hash(target)

            result = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(target),
                "--json",
            )

            self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
            report = json.loads(result.stdout)
            self.assertIn("differ only by case", report["error"])
            self.assertEqual(tree_hash(target), target_before)

    def test_archives_target_symlink_without_following_it(self) -> None:
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks are unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            target = base / "target"
            external = base / "external"
            source.mkdir()
            target.mkdir()
            external.mkdir()
            write_skill(external, "linked-skill", "external content")
            link = target / "linked-skill"
            try:
                link.symlink_to(external / "linked-skill", target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"cannot create directory symlink: {exc}")
            external_before = tree_hash(external)

            result = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(target),
                "--apply",
                "--json",
            )

            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            self.assertFalse(link.exists())
            archived_links = list(
                (target / ".archived-source-skills").glob("*/linked-skill")
            )
            self.assertEqual(len(archived_links), 1)
            self.assertTrue(archived_links[0].is_symlink())
            self.assertEqual(tree_hash(external), external_before)

    def test_staged_fingerprint_failure_keeps_previous_target(self) -> None:
        sync_module = load_sync_module()

        class CorruptingCopyOperations(sync_module.FileOperations):
            def copytree(self, source: Path, destination: Path) -> None:
                super().copytree(source, destination)
                (destination / "payload.txt").write_text("corrupted", encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            target = base / "target"
            source.mkdir()
            target.mkdir()
            write_skill(source, "mismatch-skill", "source current")
            write_skill(target, "mismatch-skill", "target old")
            args = sync_module.parse_args(
                [
                    "--source-root",
                    str(source),
                    "--target-root",
                    str(target),
                    "--apply",
                    "--json",
                ]
            )

            with self.assertRaisesRegex(RuntimeError, "Staged fingerprint mismatch"):
                sync_module.build_report(args, operations=CorruptingCopyOperations())

            self.assertEqual(
                (target / "mismatch-skill" / "payload.txt").read_text(encoding="utf-8"),
                "target old",
            )
            self.assertEqual(list(target.glob(".mismatch-skill.sync-*")), [])
            self.assertFalse((target / ".archived-source-skills").exists())

    def test_rejects_nested_roots_and_archive_inside_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            nested_target = source / "installed"
            separate_target = base / "target"
            source.mkdir()
            nested_target.mkdir()
            separate_target.mkdir()

            nested = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(nested_target),
                "--json",
            )
            archive = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(separate_target),
                "--archive-root",
                str(source / "archive"),
                "--json",
            )

            self.assertEqual(nested.returncode, 2, nested.stderr or nested.stdout)
            self.assertIn("non-nested", json.loads(nested.stdout)["error"])
            self.assertEqual(archive.returncode, 2, archive.stderr or archive.stdout)
            self.assertIn("must not be the source or inside it", json.loads(archive.stdout)["error"])

    def test_multiple_targets_use_distinct_paths_under_shared_archive_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            first = base / "target one"
            second = base / "target two"
            archive = base / "archive"
            source.mkdir()
            first.mkdir()
            second.mkdir()
            write_skill(first, "extra-skill", "first")
            write_skill(second, "extra-skill", "second")

            result = self.run_cli(
                "--source-root",
                str(source),
                "--target-root",
                str(first),
                "--target-root",
                str(second),
                "--archive-root",
                str(archive),
                "--apply",
                "--json",
            )

            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            archived_payloads = sorted(
                path.read_text(encoding="utf-8")
                for path in archive.glob("*/*/extra-skill/payload.txt")
            )
            self.assertEqual(archived_payloads, ["first", "second"])
            self.assertFalse((first / "extra-skill").exists())
            self.assertFalse((second / "extra-skill").exists())

    def test_rejects_cross_filesystem_archive_before_apply(self) -> None:
        sync_module = load_sync_module()
        target = mock.Mock()
        target.stat.return_value = SimpleNamespace(st_dev=100)
        target.__str__ = mock.Mock(return_value="/target")
        archive = mock.Mock()
        archive.__str__ = mock.Mock(return_value="/archive")
        archive_parent = mock.Mock()
        archive_parent.stat.return_value = SimpleNamespace(st_dev=200)

        with mock.patch.object(
            sync_module,
            "nearest_existing_ancestor",
            return_value=archive_parent,
        ):
            with self.assertRaisesRegex(ValueError, "same filesystem"):
                sync_module.require_same_filesystem(target, archive)

if __name__ == "__main__":
    unittest.main()
