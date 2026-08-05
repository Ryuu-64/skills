import unittest
from pathlib import Path
import re

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_ROOT = REPO_ROOT / "delivery-partner"
SKILL = SKILL_ROOT / "SKILL.md"
PROTOCOL = SKILL_ROOT / "references/delivery-protocol.md"
STATE = SKILL_ROOT / "references/state-files.md"
ADAPTER = SKILL_ROOT / "references/codex-host-adapter.md"
CASES = REPO_ROOT / "evals/delivery-partner/cases.yaml"
SMOKE = SKILL_ROOT / "evals/smoke.yaml"


def normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


class DeliveryContractTests(unittest.TestCase):
    def test_activation_is_explicit_only(self) -> None:
        skill = SKILL.read_text(encoding="utf-8")
        self.assertIn("Use only when the user explicitly invokes", skill)
        self.assertIn("Do not infer activation", skill)
        agent = yaml.safe_load(
            (SKILL_ROOT / "agents/openai.yaml").read_text(encoding="utf-8")
        )
        self.assertFalse(agent["policy"]["allow_implicit_invocation"])

        cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
        by_id = {case["id"]: case for case in cases}
        for case_id in (
            "does-not-infer-delivery-from-accepted-work",
            "does-not-infer-delivery-from-meta-topic",
        ):
            self.assertEqual(by_id[case_id]["expected"]["activation"], "forbidden")
        for case in cases:
            if case["expected"]["activation"] == "required":
                self.assertIn("$delivery-partner", case["prompt"], case["id"])

    def test_public_smoke_has_explicit_positive_and_negative_routes(self) -> None:
        cases = yaml.safe_load(SMOKE.read_text(encoding="utf-8"))["cases"]
        required = [case for case in cases if case["expected"]["activation"] == "required"]
        forbidden = [case for case in cases if case["expected"]["activation"] == "forbidden"]
        for case in required:
            self.assertRegex(
                case["prompt"],
                re.compile(r"(?:\$delivery-partner|use delivery partner)", re.IGNORECASE),
                case["id"],
            )
        self.assertEqual(
            {case["id"] for case in forbidden},
            {"does-not-infer-from-accepted-work", "does-not-infer-from-meta-topic"},
        )

    def test_main_contract_is_small_and_progressively_disclosed(self) -> None:
        self.assertLessEqual(len(SKILL.read_text(encoding="utf-8").splitlines()), 130)
        self.assertLessEqual(len(PROTOCOL.read_text(encoding="utf-8").splitlines()), 150)
        self.assertLessEqual(len(STATE.read_text(encoding="utf-8").splitlines()), 130)
        skill = normalized(SKILL)
        for required in (
            "smallest sufficient topology",
            "bounded read-only Researcher",
            "proven non-overlap",
            "one owner for final integration",
            "candidate change invalidates its previous reviews",
            "Scope drift requires renewed Product acceptance",
            "Wait only when remaining work is active or has an exact",
            "Load Details Only When Needed",
        ):
            self.assertIn(required, skill)

    def test_product_handoff_gate_requires_exact_portable_identity(self) -> None:
        skill_protocol = normalized(SKILL) + " " + normalized(PROTOCOL)
        for required in (
            "self-contained schema 3",
            "repository_id",
            "immutable `snapshot`",
            "content_digest",
            "raw bytes",
            "portable_inline",
            "acceptance authority",
            "exact artifact identity",
            "recompute SHA-256",
            "platform-only identity",
        ):
            self.assertIn(required, skill_protocol)
        self.assertIn("## Product Handoff Gate", PROTOCOL.read_text(encoding="utf-8"))

        suite = yaml.safe_load(CASES.read_text(encoding="utf-8"))
        self.assertEqual(suite["execution"]["engine"], "shared")
        by_id = {case["id"]: case for case in suite["cases"]}
        self.assertIn("accepts-product-handoff", by_id)
        self.assertTrue(by_id["rejects-drifted-portable-handoff"]["critical"])

    def test_host_goal_lifecycle_is_never_delivery_owned(self) -> None:
        skill = normalized(SKILL)
        adapter = normalized(ADAPTER)
        state = normalized(STATE)
        self.assertIn("does not create, replace, pause, resume, or clear host Goals", skill)
        self.assertIn("existing Codex Goal", skill)
        self.assertIn("does not authorize creating, replacing, pausing, resuming, or clearing a host Goal", adapter)
        self.assertIn("read-only legacy Delivery Run, not a host Goal", state)

    def test_durable_state_is_minimal_and_fail_closed(self) -> None:
        state = normalized(STATE)
        for required in (
            "delegation, multiple Writers, cross-session recovery, or explicit audit",
            "coordinator is the only writer",
            "delivery-files-v2",
            "complete repository or `portable_inline` artifact identity",
            "GOAL.md",
            "RUN.md",
            "Accepted research is immutable",
            "Unknown dispatch outcome freezes the item",
            "Candidate changes use a new directory",
            "Change one record atomically per transition",
        ):
            self.assertIn(required, state)

    def test_worker_limit_and_surface_capacity_are_separate(self) -> None:
        skill = normalized(SKILL)
        adapter = normalized(ADAPTER)
        self.assertIn("worker limit regardless of surface", skill)
        self.assertIn("do not wait merely because subagent capacity is full", skill)
        self.assertIn("Lack of subagent capacity alone does not justify waiting", adapter)

        cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
        case_ids = {case["id"] for case in cases}
        self.assertIn("respects-worker-limit", case_ids)
        self.assertIn("tries-another-surface-before-waiting", case_ids)
        for removed in (
            "selects-ready-work-before-waiting",
            "waits-only-with-exact-blocker",
            "honors-explicit-user-dispatch-pause",
        ):
            self.assertNotIn(removed, case_ids)

    def test_model_selection_stays_in_protocol(self) -> None:
        protocol = normalized(PROTOCOL)
        for profile in ("`fast`", "`research`", "`default`", "`deep`", "`review`"):
            self.assertIn(profile, protocol)
        self.assertIn("requested and host-reported effective configuration separately", protocol)

    def test_candidate_review_and_target_advance_stay_bound(self) -> None:
        protocol = normalized(PROTOCOL)
        state = normalized(STATE)
        for required in (
            "candidate change invalidates its earlier review and verification",
            "Preserve every accepted contributor",
            "mechanical-only",
            "adaptive",
            "publication-base assertion",
            "Never force or overwrite the target",
        ):
            self.assertIn(required, protocol)
        self.assertIn("Target advance creates a new derived integration record", state)

    def test_codex_task_reference_uses_case_owned_deep_link_contract(self) -> None:
        adapter = normalized(ADAPTER)
        self.assertIn("codex://threads/<exact-thread-id>", adapter)
        cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
        case = next(
            row for row in cases if row["id"] == "codex-task-reference-includes-deep-link"
        )
        by_id = {row["id"]: row for row in case["expected"]["assertions"]}
        self.assertEqual(
            by_id["includes-exact-codex-task-deep-link"]["grader_config"],
            {
                "check": "markdown-link-exact-destination",
                "destination": "codex://threads/019fc686-c03f-7b00-b4c0-ec51e7499dd8",
                "count": 1,
            },
        )
        self.assertEqual(
            by_id["rejects-noncanonical-codex-deep-links"]["grader_config"]["check"],
            "markdown-link-destination-not-in",
        )

    def test_delivery_has_no_private_runner_or_fake_host(self) -> None:
        for relative in (
            "evals/delivery-partner/runner.py",
            "evals/delivery-partner/fake_codex_app_mcp.py",
            "evals/delivery-partner/fake_task_mcp.py",
            "tests/delivery-partner/test_runner.py",
        ):
            self.assertFalse((REPO_ROOT / relative).exists(), relative)


if __name__ == "__main__":
    unittest.main()
