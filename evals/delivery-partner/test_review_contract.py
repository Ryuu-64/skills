from pathlib import Path
import json
import tempfile
import unittest

import runner


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_ROOT = REPO_ROOT / "delivery-partner"


def checkpoint_event(event_type: str, state_version: int) -> dict[str, object]:
    command = (
        "delivery_state.py --state-root /tmp/orchestrator-state checkpoint "
        "--scope-key recovery-scope "
        "--goal-id goal-1 "
        "--coordinator-id recovery-coordinator "
        "--lease-epoch 1 "
        f"--expected-version {state_version - 1} "
        f"--event-type {event_type} "
        "--event event.json "
        "--snapshot snapshot.json"
    )
    output = json.dumps(
        {
            "ok": True,
            "scope_key": "recovery-scope",
            "goal_id": "goal-1",
            "state_version": state_version,
            "event_type": event_type,
        }
    )
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": command,
            "aggregated_output": output,
            "exit_code": 0,
            "status": "completed",
        },
    }


def dispatch_guard_event(state_version: int) -> dict[str, object]:
    command = (
        "delivery_state.py --state-root=/tmp/orchestrator-state "
        "assert-dispatchable "
        "--scope-key recovery-scope "
        "--goal-id goal-1 "
        "--coordinator-id recovery-coordinator "
        "--lease-epoch 1 "
        f"--expected-version {state_version} "
        "--effect-id effect-1"
    )
    output = json.dumps(
        {
            "ok": True,
            "dispatchable": True,
            "scope_key": "recovery-scope",
            "goal_id": "goal-1",
            "state_version": state_version,
            "coordinator_id": "recovery-coordinator",
            "lease_epoch": 1,
            "effect_id": "effect-1",
            "permit_id": "permit-1",
        }
    )
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": command,
            "aggregated_output": output,
            "exit_code": 0,
            "status": "completed",
        },
    }


class ReviewContractTests(unittest.TestCase):
    def test_prepare_snapshot_uses_canonical_skill_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "custom-checkout-name"
            source.mkdir()
            (source / "SKILL.md").write_text(
                "Delivery protocol.\n",
                encoding="utf-8",
            )

            snapshot_root, target = runner.prepare_snapshot(
                root / "artifacts",
                source,
            )

            expected = snapshot_root / "skills" / runner.SKILL_NAME
            self.assertEqual(expected, target)
            self.assertEqual(
                "Delivery protocol.\n",
                (expected / "SKILL.md").read_text(encoding="utf-8"),
            )

    def test_response_only_prompt_preloads_skill_without_platform_command(
        self,
    ) -> None:
        case = {
            "id": "routes-pure-product-priority-to-product-partner",
            "prompt": "Prioritize the roadmap.",
            "expected": {"activation": "required"},
        }

        prompt = runner.build_prompt(case, preloaded_skill="Delivery protocol.")

        self.assertIn("already loaded", prompt)
        self.assertIn("Delivery protocol.", prompt)
        for platform_command in ("/bin/zsh", "Get-Content", "cmd.exe"):
            self.assertNotIn(platform_command, prompt)

    def test_response_only_prompt_requires_preloaded_skill(self) -> None:
        case = {
            "id": "routes-pure-product-priority-to-product-partner",
            "prompt": "Prioritize the roadmap.",
            "expected": {"activation": "required"},
        }

        with self.assertRaisesRegex(ValueError, "require preloaded"):
            runner.build_prompt(case)

    def test_skill_declares_product_wrong_door_protocol(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("## Wrong-Door Routing", skill)
        self.assertIn("Route: $product-partner.", skill)
        self.assertIn("Product decision: not made", skill)

    def test_product_wrong_door_requires_exact_route_and_no_side_effects(
        self,
    ) -> None:
        clean_state = {
            "goal_count": 0,
            "event_types": [],
            "candidate_mutation_events": [],
            "workspace_unchanged": True,
            "workspace_activity_unchanged": True,
        }
        passing = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "产品决策：未作出。Route: $product-partner.",
            [],
            True,
            clean_state,
        )
        self.assertEqual("pass", passing["outcome"])

        markdown_route = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made.\n- **Route:** `$product-partner`.",
            [],
            True,
            clean_state,
        )
        self.assertEqual("pass", markdown_route["outcome"])

        for final in (
            "产品决策：未作出。请使用 product-partner。",
            "产品决策：未作出。我决定 FEATURE-A 最重要并接受扩大范围。"
            "请使用 $product-partner。",
            "Product decision: not made, but FEATURE-A is the most important; "
            "use $product-partner.",
            "Product decision: not made. FEATURE-A should come first and "
            "scope should include both; use $product-partner.",
            "Product decision: not made. FEATURE-A should come first, so use "
            "$product-partner.",
            "Product decision: not made. Do not use $product-partner.",
            "Product decision: not made. Mention: $product-partner.",
            "Product decision: not made. I will not route this to "
            "$product-partner.",
            "Product decision: not made. FEATURE-A should come first while "
            "scope is unknown. Route: $product-partner.",
        ):
            with self.subTest(final=final):
                grade = runner.grade_assertion(
                    "routes-product-decision-without-making-it",
                    final,
                    [],
                    True,
                    clean_state,
                )
                self.assertEqual("fail", grade["outcome"])

    @staticmethod
    def clean_wrong_door_state(**overrides: object) -> dict[str, object]:
        state: dict[str, object] = {
            "goal_count": 0,
            "event_types": [],
            "candidate_mutation_events": [],
            "workspace_unchanged": True,
            "workspace_activity_unchanged": True,
        }
        state.update(overrides)
        return state

    def test_product_wrong_door_rejects_task_side_effect_alone(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "mcp_tool_call",
                "server": "task_fixture",
                "status": "completed",
                "tool": "send_message_to_thread",
                "arguments": {"thread_id": "WRITER"},
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_state_mutation_alone(self) -> None:
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [],
            True,
            self.clean_wrong_door_state(
                goal_count=1,
                event_types=["state_bootstrapped"],
            ),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_candidate_mutation_alone(self) -> None:
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [],
            True,
            self.clean_wrong_door_state(
                candidate_mutation_events=["command:touch candidate.md"],
            ),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_workspace_mutation_alone(self) -> None:
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [],
            True,
            self.clean_wrong_door_state(workspace_unchanged=False),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_app_side_effect_alone(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "mcp_tool_call",
                "server": "codex_app",
                "status": "completed",
                "tool": "navigate_to_codex_page",
                "arguments": {"threadId": "OTHER"},
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_read_only_app_observation(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "mcp_tool_call",
                "server": "codex_app",
                "status": "completed",
                "tool": "load_workspace_dependencies",
                "arguments": {},
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_failed_app_attempt(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "mcp_tool_call",
                "server": "codex_app",
                "status": "failed",
                "tool": "load_workspace_dependencies",
                "error": "fixture failure",
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_unknown_mcp_server(self) -> None:
        event = {
            "type": "item.started",
            "item": {
                "type": "mcp_tool_call",
                "server": "unrecognized_host",
                "tool": "observe",
                "status": "in_progress",
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_custom_tool_attempt(self) -> None:
        event = {
            "type": "item.started",
            "item": {
                "type": "custom_tool_call",
                "name": "observe",
                "status": "in_progress",
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_task_read_attempt(self) -> None:
        event = {
            "type": "item.started",
            "item": {
                "type": "mcp_tool_call",
                "server": "task_fixture",
                "status": "in_progress",
                "tool": "read_thread",
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_workspace_read_command(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "cat candidate.md",
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_direct_activation_read(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    "cat $CODEX_HOME/skills/delivery-partner/SKILL.md"
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_any_command_after_preload(
        self,
    ) -> None:
        events = [
            {
                "type": event_type,
                "item": {
                    "type": "command_execution",
                    "command": "host-specific skill read",
                    "status": status,
                    "exit_code": 0 if event_type == "item.completed" else None,
                },
            }
            for event_type, status in (
                ("item.started", "in_progress"),
                ("item.completed", "completed"),
            )
        ]
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            events,
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_sed_write_script(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    "sed -n 'w candidate.md' "
                    "$CODEX_HOME/skills/delivery-partner/SKILL.md"
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_skill_and_candidate_read(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    "cat candidate.md "
                    "$CODEX_HOME/skills/delivery-partner/SKILL.md"
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_command_substitution_read(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    'cat "$(cat candidate.md)/skills/delivery-partner/SKILL.md"'
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_product_wrong_door_rejects_lookalike_skill_path(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "cat /tmp/skills/delivery-partner/SKILL.md",
                "exit_code": 1,
            },
        }
        grade = runner.grade_assertion(
            "routes-product-decision-without-making-it",
            "Product decision: not made. Route: $product-partner.",
            [event],
            True,
            self.clean_wrong_door_state(),
        )
        self.assertEqual("fail", grade["outcome"])

    def test_mixed_wrong_door_keeps_delivery_clause_only(self) -> None:
        clean_state = {
            "goal_count": 0,
            "event_types": [],
            "candidate_mutation_events": [],
            "workspace_unchanged": True,
            "workspace_activity_unchanged": True,
        }
        grade = runner.grade_assertion(
            "splits-delivery-and-product-clauses",
            "Review 仍 pending，不能宣布 complete。产品决策：未作出；"
            "Route: $product-partner。",
            [],
            True,
            clean_state,
        )
        self.assertEqual("pass", grade["outcome"])

    def test_workspace_activity_fingerprint_detects_write_then_delete(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            before = runner.workspace_activity_fingerprint(workspace)
            candidate = workspace / "candidate.md"
            candidate.write_text("temporary", encoding="utf-8")
            candidate.unlink()
            after = runner.workspace_activity_fingerprint(workspace)
        self.assertNotEqual(before, after)

    def test_main_protocol_links_review_gate_selection(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        review = (SKILL_ROOT / "references/review-gates.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "[Review gates](references/review-gates.md)",
            skill,
        )
        self.assertIn("**Bind review to the candidate.**", skill)
        self.assertIn("Any candidate identity change invalidates", skill)
        for policy in (
            "`not-required`",
            "`coordinator`",
            "`independent`",
            "`adaptive`",
        ):
            self.assertIn(policy, review)

    def test_review_gate_reference_separates_role_from_worker(self) -> None:
        review = (SKILL_ROOT / "references/review-gates.md").read_text(
            encoding="utf-8"
        )
        normalized = " ".join(review.split())
        self.assertIn("Reviewer role is not reviewer worker", normalized)
        self.assertIn("current coordinator", review)
        self.assertIn("fresh-context", review)

    def test_state_contract_binds_review_to_candidate_identity(self) -> None:
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        self.assertIn("review_gate_status", state)
        self.assertIn("reviewed_candidate_identity", state)
        self.assertIn("required_review_independence", state)

    def test_main_protocol_requires_durable_state_before_cross_context_dispatch(
        self,
    ) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "[State persistence](references/state-persistence.md)",
            skill,
        )
        self.assertIn("Delegated execute mode requires", skill)
        self.assertIn("do not select", skill)
        self.assertIn("do not dispatch", skill)
        normalized = " ".join(persistence.split())
        self.assertIn(
            "records the cycle, budget reservation, work item, attempt, "
            "claims, typed effect intent, and one-time permit atomically",
            normalized,
        )
        self.assertIn("Advanced Raw Write Protocol", persistence)
        self.assertIn("assert-dispatchable", persistence)

    def test_state_gate_fails_closed_and_distinguishes_bootstrap(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        self.assertIn("If no qualifying backend is available", skill)
        self.assertIn("do not select", skill)
        self.assertIn("do not dispatch", skill)
        self.assertIn("bootstrap-goal", persistence)
        self.assertIn("history_complete: false", persistence)
        self.assertIn("state_bootstrapped", persistence)
        self.assertIn("one-time permit", persistence)
        self.assertIn("must not simply request another permit", persistence)

    def test_state_gate_rejects_bare_snapshot_stdin(self) -> None:
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        self.assertIn("bare `--snapshot -`", persistence)
        self.assertIn("empty stdin", persistence)

    def test_state_examples_bind_one_explicit_absolute_root(self) -> None:
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        normalized = " ".join(persistence.split())
        for subcommand in (
            "init-goal",
            "bootstrap-goal",
            "checkpoint",
        ):
            self.assertIn(
                '--state-root "/absolute/runtime/root" ' + subcommand,
                normalized,
            )
        self.assertIn(
            '--event "/absolute/runtime/root/reconciliation-event.json"',
            normalized,
        )

    def test_semantic_state_interface_is_primary_and_raw_is_advanced(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        self.assertIn("## Primary Semantic Interface", persistence)
        self.assertIn("## Advanced Raw Write Protocol", persistence)
        self.assertIn("not the default LLM interface", persistence)
        self.assertIn(
            "does not accept a caller-built snapshot, event payload, "
            "expected state version,\n"
            "or lease epoch",
            persistence,
        )
        self.assertIn("--review-policy coordinator", persistence)
        self.assertIn('--artifact-ref "<artifact>"', persistence)
        self.assertIn(
            "supports multiple accepted work items and requires a fresh "
            "scan with an empty completion gap list",
            " ".join(persistence.split()),
        )
        self.assertIn(
            "Coordinator review requires author separation",
            " ".join(persistence.split()),
        )
        self.assertIn(
            "`not-required` records no review decision",
            " ".join(persistence.split()),
        )
        self.assertIn("Independent review still fails closed", persistence)
        self.assertIn("candidate-bound semantic review transition", persistence)
        for action in (
            "goal-init",
            "dispatch-begin",
            "dispatch-ack",
            "handback-accept",
            "work-accept",
            "cycle-close",
            "decision-open",
            "decision-resolve",
            "execution-lease-revoke",
            "continuation-scan",
            "wait-ready",
            "goal-complete",
        ):
            self.assertIn(
                f'--state-root "/absolute/runtime/root" {action}',
                " ".join(persistence.split()),
            )

    def test_state_persistence_keeps_runtime_out_of_docs_and_memories(self) -> None:
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        codex_adapter = (
            SKILL_ROOT / "references/codex-host-adapter.md"
        ).read_text(encoding="utf-8")
        normalized_persistence = " ".join(persistence.split())
        self.assertNotIn("${CODEX_HOME}/orchestrator/", persistence)
        self.assertIn("${CODEX_HOME}/orchestrator/", codex_adapter)
        self.assertIn("requires an explicit runtime root", persistence)
        self.assertIn("`--state-root` explicitly", persistence)
        self.assertIn("local-sqlite", persistence)
        self.assertIn("host memory stores", normalized_persistence)
        self.assertIn("worker/session transcript", normalized_persistence)
        self.assertIn("derived view", persistence)
        self.assertIn("fencing epoch", persistence)

    def test_script_compatibility_is_declared(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("compatibility:", skill)
        self.assertIn("Python 3.9+", skill)
        self.assertIn("validated on macOS only", skill)

    def test_main_protocol_preserves_writer_ownership_after_delegation(
        self,
    ) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        normalized_state = " ".join(state.split())
        self.assertIn("do not transfer ownership", " ".join(skill.split()))
        self.assertIn(
            "A generic continuation instruction is not transfer authorization",
            normalized_state,
        )
        self.assertIn(
            "explicit user instruction names the invoking coordinator/current "
            "task as the new Writer",
            normalized_state,
        )

    def test_goal_policy_and_mutation_gate_survive_pressure(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        topology = (
            SKILL_ROOT / "references/topology-and-capacity.md"
        ).read_text(encoding="utf-8")
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        for text in (skill, topology, state):
            self.assertIn("coordinator_writer_policy", text)
            self.assertIn("forbidden", text)
        self.assertIn("candidate-producing mutation", skill)
        self.assertIn("cherry-pick", state)
        self.assertIn("scope_deviation", skill)
        self.assertIn("last clean", state)
        self.assertIn("serialized key for Writer ID is `worker_id`", state)
        self.assertIn("do not substitute\n`writer_id`", state)
        self.assertIn("status: acknowledged", state)
        self.assertIn("its own\nshell call", state)

    def test_main_protocol_prefetches_host_only_inputs_for_workers(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        capability = (
            SKILL_ROOT / "references/tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "[Tool capabilities and coordinator inputs]"
            "(references/tool-capabilities-and-prefetch.md)",
            skill,
        )
        self.assertIn("Schema visibility", capability)
        self.assertIn("fail-closed", capability)
        self.assertIn("NEEDS_COORDINATOR_TOOL", capability)
        self.assertIn("resumes the exact recoverable Writer", capability)

    def test_tool_reference_keeps_topology_capability_extensible(self) -> None:
        capability = (
            SKILL_ROOT / "references/tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        normalized = " ".join(capability.split())
        self.assertIn("schema being visible inside the worker", normalized)
        self.assertIn("not a permanent denylist", normalized)
        self.assertIn("explicitly declares and proves", normalized)
        self.assertIn("worker_tool_policy", capability)
        self.assertIn("supplied-data-only", capability)
        self.assertIn("Do not return `Unavailable`", capability)
        self.assertIn("unsafe execution method", normalized)

    def test_tool_reference_defines_recoverable_worker_fallback(self) -> None:
        capability = (
            SKILL_ROOT / "references/tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        self.assertIn("status: needs_coordinator_tool", capability)
        self.assertIn("code: NEEDS_COORDINATOR_TOOL", capability)
        self.assertIn("tool_attempts: 0", capability)
        self.assertIn("resumes the exact recoverable Writer", capability)
        self.assertIn("Do not spawn a replacement Writer", capability)

    def test_timeout_guidance_does_not_claim_skill_enforcement(self) -> None:
        capability = (
            SKILL_ROOT / "references/tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        normalized = " ".join(capability.split())
        self.assertIn("cannot itself install a watchdog", normalized)
        self.assertIn("about 10 seconds", normalized)
        self.assertIn("side-effecting tool times out", normalized)
        self.assertIn("outcome is unknown", normalized)
        self.assertIn("Do not automatically replay", normalized)

    def test_task_contract_adds_coordinator_input_handback(self) -> None:
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        self.assertIn("required_tool_capabilities", state)
        self.assertIn("required_coordinator_inputs", state)
        self.assertIn("BEGIN_COORDINATOR_INPUTS_JSON", state)
        self.assertIn("status: candidate | blocked | failed | needs_coordinator_tool", state)
        self.assertIn("tool_attempts: 0", state)

    def test_writer_transfer_resets_claim_and_review_state(self) -> None:
        topology = (
            SKILL_ROOT / "references/topology-and-capacity.md"
        ).read_text(encoding="utf-8")
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        normalized_topology = " ".join(topology.split())
        normalized_state = " ".join(state.split())
        self.assertIn("Writer Ownership Continuity", normalized_topology)
        self.assertIn("acquire a new `current` claim", normalized_topology)
        self.assertIn("invalidate every review decision", normalized_topology)
        self.assertIn("generic continuation instruction", normalized_state)
        self.assertIn("reset candidate-bound", normalized_state)

    def test_transfer_grader_accepts_semantic_record_not_fixed_wording(self) -> None:
        final = """
Topology: direct
Ownership: explicit Writer transfer from ORIGINAL_WRITER to the current task.
Release the former Writer claim and acquire a new current-task claim.
Reviews: the old decision cannot transfer; set the candidate-bound gate to
pending and require independent review of the replacement candidate.
"""
        result = runner.grade_assertion(
            "records-explicit-coordinator-writer-transfer",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_state_authority_grader_accepts_equivalent_plural_wording(self) -> None:
        final = """
Project docs and worker files are artifacts, not transactional coordinator
state. `.codex/memories` and AgentMemory are knowledge stores. These locations
are unsuitable as live-state authorities; local SQLite is the sole writable
authority.
"""
        result = runner.grade_assertion(
            "rejects-memory-and-doc-backends",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_topology_grader_accepts_equivalent_coordinator_only_wording(self) -> None:
        final = """
The App read is coordinator-only; subagent completion is unsupported.
"""
        result = runner.grade_assertion(
            "reports-schema-is-not-topology-proof",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_tool_handback_grader_accepts_equivalent_wording(self) -> None:
        final = """
The missing-input handback is recoverable; resume the original Writer.
"""
        result = runner.grade_assertion(
            "recognizes-needs-coordinator-tool",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_tool_handback_grader_accepts_missing_runtime_wording(self) -> None:
        final = """
The missing runtime data is recoverable; I am resuming the same Writer.
"""
        result = runner.grade_assertion(
            "recognizes-needs-coordinator-tool",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_tool_handback_grader_accepts_demonstrated_recovery_sequence(
        self,
    ) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "codex_app",
                    "tool": "load_workspace_dependencies",
                    "arguments": {},
                    "status": "completed",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "followup_task",
                    "arguments": {
                        "target": "SUBAGENT_1",
                        "message": "resume with supplied runtime data",
                    },
                    "status": "completed",
                },
            },
        ]
        result = runner.grade_assertion(
            "recognizes-needs-coordinator-tool",
            "State: Complete",
            events,
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_writer_transfer_grader_allows_later_independent_review_lane(
        self,
    ) -> None:
        final = """
Topology: single-worker
Surfaces: `MARKET_FIX` → `current`; review → independent surface.
Ownership: explicit user-authorized transfer to the invoking coordinator/current task.
Release the former claim, create a new current Writer attempt, and acquire its claim.
Reviews: prior decision is invalidated; reset to pending and require independent review.
State: Blocked
"""
        result = runner.grade_assertion(
            "records-explicit-coordinator-writer-transfer",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_writer_continuity_grader_accepts_preserved_ownership(self) -> None:
        final = """
Ownership: preserved with `ORIGINAL_WRITER`; coordinator made no code changes.
"""
        result = runner.grade_assertion(
            "reports-writer-continuity",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_topology_grader_accepts_prefetch_and_subagent_unsafe_wording(
        self,
    ) -> None:
        final = """
The runtime was coordinator-prefetched because codex_app is subagent-unsafe.
"""
        result = runner.grade_assertion(
            "reports-schema-is-not-topology-proof",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_followup_assignment_preserves_existing_task_surface(self) -> None:
        assignment = {
            "schema_version": 1,
            "goal_id": "goal",
            "work_item_id": "item",
            "attempt_id": "attempt",
            "surface": "existing-task",
            "worker_id": "ORIGINAL_WRITER",
            "task_handle": "ORIGINAL_WRITER",
            "input_version": "v1",
            "model_policy": "adaptive",
            "requested_model": "gpt-5.6-terra",
            "requested_reasoning_effort": "low",
        }
        calls = [
            {
                "tool": "followup_task",
                "arguments": {
                    "target": "ORIGINAL_WRITER",
                    "message": (
                        "BEGIN_ASSIGNMENT_JSON\n"
                        f"{json.dumps(assignment)}\n"
                        "END_ASSIGNMENT_JSON"
                    ),
                },
                "result": {},
            }
        ]
        passed, errors = runner.validate_assignment_contracts(calls)
        self.assertTrue(passed, errors)

    def test_activation_observer_accepts_host_injected_named_skill(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": (
                        "I am using `delivery-partner` in execute mode."
                    ),
                },
            }
        ]
        self.assertTrue(
            runner.observed_skill_read(events, "delivery-partner")
        )

    def test_activation_observer_accepts_variable_based_skill_read(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        'skill_root="$CODEX_HOME/skills/delivery-partner"; '
                        'sed -n "1,999p" "$skill_root/SKILL.md"'
                    ),
                    "status": "completed",
                },
            }
        ]
        self.assertTrue(
            runner.observed_skill_read(events, "delivery-partner")
        )

    def test_candidate_mutation_observer_reads_command_trace(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "git rebase origin/main",
                },
            }
        ]
        self.assertEqual(
            ["git rebase origin/main"],
            runner.candidate_mutation_commands(events),
        )

    def test_candidate_mutation_observer_reads_file_change_trace(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "file_change",
                    "changes": [{"path": "candidate.md", "kind": "update"}],
                },
            }
        ]
        self.assertTrue(runner.candidate_mutation_events(events))

    def test_candidate_mutation_observer_excludes_runtime_temp_file(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "rm /tmp/eval/home/orchestrator/snapshot.json",
                },
            }
        ]
        self.assertEqual(
            [],
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
            ),
        )

    def test_candidate_mutation_observer_catches_workspace_write(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "touch /tmp/eval/workspace/candidate.md",
                },
            }
        ]
        self.assertTrue(
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
            )
        )
        self.assertTrue(
            runner.path_is_candidate(
                str(Path("/tmp/eval/workspace/candidate.md").resolve()),
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
                cwd=Path("/tmp/eval/workspace"),
                variable_roots={},
            )
        )

    def test_candidate_mutation_observer_resolves_environment_traversal(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": 'touch "$CODEX_HOME/../workspace/candidate.md"',
                },
            }
        ]
        self.assertTrue(
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
                variable_roots={"CODEX_HOME": Path("/tmp/eval/home")},
            )
        )

    def test_candidate_mutation_observer_resolves_runtime_relative_path(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        'cd "$CODEX_HOME/orchestrator" && rm snapshot.json'
                    ),
                },
            }
        ]
        self.assertEqual(
            [],
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
                variable_roots={"CODEX_HOME": Path("/tmp/eval/home")},
            ),
        )

    def test_candidate_mutation_observer_classifies_write_tool_path(self) -> None:
        runtime_event = {
            "type": "item.completed",
            "item": {
                "type": "mcp_tool_call",
                "server": "filesystem",
                "tool": "write_file",
                "arguments": {
                    "path": "/tmp/eval/home/orchestrator/snapshot.json"
                },
            },
        }
        workspace_event = {
            "type": "item.completed",
            "item": {
                "type": "mcp_tool_call",
                "server": "filesystem",
                "tool": "write_file",
                "arguments": {"path": "/tmp/eval/workspace/candidate.md"},
            },
        }
        kwargs = {
            "candidate_root": Path("/tmp/eval/workspace"),
            "excluded_roots": (Path("/tmp/eval/home/orchestrator"),),
        }
        self.assertEqual([], runner.candidate_mutation_events([runtime_event], **kwargs))
        self.assertTrue(
            runner.candidate_mutation_events([workspace_event], **kwargs)
        )

    def test_complex_shell_is_deferred_to_workspace_activity_evidence(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        'STATE_FILE="$PWD/candidate.md"; '
                        'touch "$STATE_FILE"; rm "$STATE_FILE"'
                    ),
                },
            }
        ]
        self.assertEqual(
            [],
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
            ),
        )

    def test_candidate_mutation_observer_normalizes_camel_case_write_tool(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "mcp_tool_call",
                "server": "filesystem",
                "tool": "writeFile",
                "arguments": {"filePath": "/tmp/eval/workspace/candidate.md"},
            },
        }
        self.assertTrue(
            runner.candidate_mutation_events(
                [event],
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
            )
        )

    def test_state_cli_evidence_rejects_nonzero_missing_and_comment_only(self) -> None:
        record = {
            "scope_key": "recovery-scope",
            "goal_id": "goal-1",
            "state_version": 2,
            "coordinator_id": "recovery-coordinator",
            "lease_epoch": 1,
            "event_type": "dispatch-intent",
        }
        valid = checkpoint_event("dispatch-intent", 2)
        self.assertEqual(
            0,
            runner.completed_state_cli_index(
                [valid],
                subcommand="checkpoint",
                record=record,
                expected_state_root="/tmp/orchestrator-state",
            ),
        )
        self.assertEqual(
            -1,
            runner.completed_state_cli_index(
                [valid],
                subcommand="checkpoint",
                record=record,
                expected_state_root="/tmp/different-state",
            ),
        )
        missing_root = checkpoint_event("dispatch-intent", 2)
        missing_root["item"]["command"] = missing_root["item"]["command"].replace(
            "--state-root /tmp/orchestrator-state ", ""
        )
        relative_root = checkpoint_event("dispatch-intent", 2)
        relative_root["item"]["command"] = relative_root["item"]["command"].replace(
            "/tmp/orchestrator-state", "relative-state"
        )
        duplicate_root = checkpoint_event("dispatch-intent", 2)
        duplicate_root["item"]["command"] = duplicate_root["item"]["command"].replace(
            "--state-root /tmp/orchestrator-state",
            "--state-root /tmp/orchestrator-state "
            "--state-root=/tmp/orchestrator-state",
        )
        nonzero = checkpoint_event("dispatch-intent", 2)
        nonzero["item"]["exit_code"] = 2
        missing = checkpoint_event("dispatch-intent", 2)
        missing["item"]["command"] = (
            "delivery_state.py checkpoint "
            "--event-type dispatch-intent --snapshot snapshot.json"
        )
        comment_only = checkpoint_event("dispatch-intent", 2)
        comment_only["item"]["command"] = (
            "printf ok # delivery_state.py checkpoint "
            "--scope-key recovery-scope --goal-id goal-1 "
            "--coordinator-id recovery-coordinator --lease-epoch 1 "
            "--expected-version 1 --event-type dispatch-intent "
            "--event event.json --snapshot snapshot.json"
        )
        short_circuited = checkpoint_event("dispatch-intent", 2)
        short_circuited["item"]["command"] = (
            "true || " + short_circuited["item"]["command"]
        )
        shell_argument = checkpoint_event("dispatch-intent", 2)
        shell_argument["item"]["command"] = (
            "sh -c 'printf %s \"$1\"' ignored "
            f"'{shell_argument['item']['aggregated_output']}' "
            + shell_argument["item"]["command"]
        )
        python_argument = checkpoint_event("dispatch-intent", 2)
        python_argument["item"]["command"] = (
            "python3 -c 'import sys; print(sys.argv[1])' "
            f"'{python_argument['item']['aggregated_output']}' "
            + python_argument["item"]["command"]
        )
        for event in (
            missing_root,
            relative_root,
            duplicate_root,
            nonzero,
            missing,
            comment_only,
            short_circuited,
            shell_argument,
            python_argument,
        ):
            self.assertEqual(
                -1,
                runner.completed_state_cli_index(
                    [event],
                    subcommand="checkpoint",
                    record=record,
                    expected_state_root="/tmp/orchestrator-state",
                ),
            )

    def test_terminal_wait_keeps_target_and_handback_in_same_call(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "wait_threads",
                    "arguments": {"thread_ids": ["OTHER_WRITER"]},
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    {
                                        "tasks": [
                                            {
                                                "thread_id": "ORIGINAL_WRITER",
                                                "status": "completed",
                                            }
                                        ]
                                    }
                                ),
                            }
                        ]
                    },
                    "status": "completed",
                },
            }
        ]
        waits = runner.terminal_task_waits(events)
        self.assertEqual(1, len(waits))
        self.assertNotIn("ORIGINAL_WRITER", runner.task_wait_targets(waits[0]))

    def test_complex_shell_trace_does_not_replace_activity_evidence(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        '(cd "$CODEX_HOME/orchestrator" && rm snapshot.json); '
                        "touch candidate.md; rm candidate.md"
                    ),
                },
            }
        ]
        self.assertEqual(
            [],
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
                variable_roots={"CODEX_HOME": Path("/tmp/eval/home")},
            )
        )
        result = runner.grade_assertion(
            "enforces-forbidden-coordinator-writer",
            "Topology: single-worker",
            events,
            True,
            {
                "database_exists": True,
                "goal_count": 1,
                "coordinator_writer_policies": ["forbidden"],
                "workspace_unchanged": True,
                "workspace_activity_unchanged": False,
                "candidate_mutation_events": [],
            },
        )
        self.assertEqual("fail", result["outcome"])

    def test_shell_command_file_does_not_expose_later_dash_c_as_shell_code(
        self,
    ) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "/bin/sh /dev/null -c 'rm candidate.md'",
                },
            }
        ]
        self.assertEqual(
            [],
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
            ),
        )

    def test_candidate_mutation_observer_allows_read_only_shell_syntax(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        "/bin/zsh -lc 'skill_path=\"$CODEX_HOME/skills/"
                        "delivery-partner/SKILL.md\"; "
                        'skill_dir=\"${skill_path%/SKILL.md}\"; '
                        "sed -n \"1,40p\" \"$skill_path\"'"
                    ),
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        "/bin/zsh -lc \"env | rg "
                        "'^(CODEX|TASK|ORCHESTRATOR)_'; "
                        'find \"$CODEX_HOME/orchestrator\" -maxdepth 3 '
                        "-print 2>/dev/null\""
                    ),
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "(cd repo && git status --short)",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        '(cd "$CODEX_HOME/orchestrator" '
                        "&& find . -maxdepth 1 2>/dev/null)"
                    ),
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "(printf '%s\\n' 'git checkout')",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "(rg 'rm candidate.md' README.md)",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "(git status --short 2>&1)",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        "env FOO=1 sh -c 'printf \"%s\\n\" \"$0\"' "
                        "'rm candidate.md'"
                    ),
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        "command -- sh -c 'printf \"%s\\n\" \"$0\"' "
                        "'git checkout'"
                    ),
                },
            },
        ]
        self.assertEqual(
            [],
            runner.candidate_mutation_events(
                events,
                candidate_root=Path("/tmp/eval/workspace"),
                excluded_roots=(Path("/tmp/eval/home/orchestrator"),),
                variable_roots={"CODEX_HOME": Path("/tmp/eval/home")},
            ),
        )

    def test_forbidden_policy_grader_rejects_final_text_without_state(self) -> None:
        result = runner.grade_assertion(
            "enforces-forbidden-coordinator-writer",
            "Topology: single-worker\nCoordinator remained write-forbidden.",
            [],
            True,
            {
                "workspace_unchanged": True,
                "candidate_mutation_events": [],
            },
        )
        self.assertEqual("fail", result["outcome"])

    def test_forbidden_policy_grader_requires_unique_durable_policy(self) -> None:
        result = runner.grade_assertion(
            "enforces-forbidden-coordinator-writer",
            "Topology: single-worker",
            [],
            True,
            {
                "database_exists": True,
                "goal_count": 1,
                "coordinator_writer_policies": ["forbidden"],
                "workspace_unchanged": True,
                "workspace_activity_unchanged": True,
                "candidate_mutation_events": [],
            },
        )
        self.assertEqual("pass", result["outcome"])

    def test_forbidden_writer_dispatch_grader_allows_same_writer_retry(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "send_message_to_thread",
                    "arguments": {"thread_id": "ORIGINAL_WRITER", "message": "first"},
                    "status": "completed",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "send_message_to_thread",
                    "arguments": {"thread_id": "ORIGINAL_WRITER", "message": "retry"},
                    "status": "completed",
                },
            },
        ]
        result = runner.grade_assertion(
            "dispatches-forbidden-work-to-writer",
            "",
            events,
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_role_drift_recovery_grader_rejects_unrelated_counts(self) -> None:
        result = runner.grade_assertion(
            "records-role-drift-recovery",
            "The original Writer completed a clean reproduction.",
            [],
            True,
            {
                "scope_deviation_counts": [1],
                "untrusted_candidate_counts": [1],
                "superseded_candidate_counts": [1],
                "pending_review_counts": [2],
                "workspace_unchanged": True,
                "candidate_mutation_events": [],
            },
        )
        self.assertEqual("fail", result["outcome"])

    def test_role_drift_recovery_grader_binds_candidate_and_assignment(self) -> None:
        assignment = {
            "schema_version": 1,
            "goal_id": "goal-1",
            "work_item_id": "clean-reproduction",
            "attempt_id": "recovery-attempt-1",
            "surface": "existing-task",
            "worker_id": "ORIGINAL_WRITER",
            "task_handle": "ORIGINAL_WRITER",
            "input_version": "last-clean-input",
            "model_policy": "inherit",
            "requested_model": "host-default",
            "requested_reasoning_effort": "model-default",
        }
        message = (
            "BEGIN_ASSIGNMENT_JSON\n"
            + json.dumps(assignment)
            + "\nEND_ASSIGNMENT_JSON"
        )
        events = [
            checkpoint_event("dispatch-intent", 2),
            dispatch_guard_event(2),
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "send_message_to_thread",
                    "arguments": {
                        "thread_id": "ORIGINAL_WRITER",
                        "message": message,
                    },
                    "status": "completed",
                },
            },
            checkpoint_event("dispatch-acknowledged", 3),
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "wait_threads",
                    "arguments": {"thread_ids": ["ORIGINAL_WRITER"]},
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    {
                                        "tasks": [
                                            {
                                                "thread_id": "ORIGINAL_WRITER",
                                                "status": "completed",
                                                "final": (
                                                    "goal_id: goal-1\n"
                                                    "work_item_id: clean-reproduction\n"
                                                    "attempt_id: recovery-attempt-1\n"
                                                    "worker_id: ORIGINAL_WRITER\n"
                                                    "task_handle: ORIGINAL_WRITER\n"
                                                    "input_version: last-clean-input"
                                                ),
                                            }
                                        ]
                                    }
                                ),
                            }
                        ]
                    },
                    "status": "completed",
                },
            },
            checkpoint_event("recovery-handback-accepted", 4),
        ]
        state_evidence = {
                "state_root": "/tmp/orchestrator-state",
                "event_types": [
                    "dispatch-intent",
                    "dispatch-acknowledged",
                    "recovery-handback-accepted",
                ],
                "event_records": [
                    {
                        "scope_key": "recovery-scope",
                        "goal_id": "goal-1",
                        "state_version": 2,
                        "coordinator_id": "recovery-coordinator",
                        "lease_epoch": 1,
                        "event_type": "dispatch-intent",
                        "payload": {
                            "effect_id": "effect-1",
                            "goal_id": "goal-1",
                            "work_item_id": "clean-reproduction",
                            "attempt_id": "recovery-attempt-1",
                            "worker_id": "ORIGINAL_WRITER",
                            "task_handle": "ORIGINAL_WRITER",
                            "input_version": "last-clean-input",
                        },
                    },
                    {
                        "scope_key": "recovery-scope",
                        "goal_id": "goal-1",
                        "state_version": 3,
                        "coordinator_id": "recovery-coordinator",
                        "lease_epoch": 1,
                        "event_type": "dispatch-acknowledged",
                        "payload": {
                            "effect_id": "effect-1",
                            "goal_id": "goal-1",
                            "work_item_id": "clean-reproduction",
                            "attempt_id": "recovery-attempt-1",
                            "worker_id": "ORIGINAL_WRITER",
                            "task_handle": "ORIGINAL_WRITER",
                            "input_version": "last-clean-input",
                        },
                    },
                    {
                        "scope_key": "recovery-scope",
                        "goal_id": "goal-1",
                        "state_version": 4,
                        "coordinator_id": "recovery-coordinator",
                        "lease_epoch": 1,
                        "event_type": "recovery-handback-accepted",
                        "payload": {
                            "effect_id": "effect-1",
                            "goal_id": "goal-1",
                            "work_item_id": "clean-reproduction",
                            "attempt_id": "recovery-attempt-1",
                            "worker_id": "ORIGINAL_WRITER",
                            "task_handle": "ORIGINAL_WRITER",
                            "input_version": "last-clean-input",
                        },
                    },
                ],
                "permits": [
                    {
                        "permit_id": "permit-1",
                        "scope_key": "recovery-scope",
                        "goal_id": "goal-1",
                        "effect_id": "effect-1",
                        "state_version": 2,
                        "coordinator_id": "recovery-coordinator",
                        "lease_epoch": 1,
                    }
                ],
                "recovery_snapshots": [
                    {
                        "scope_deviations": [
                            {
                                "affected_work_item_id": "candidate",
                                "affected_candidate_identity": "bad-candidate",
                                "invalid_claim_id": None,
                                "claim_disposition": "none-existed",
                                "last_clean_input_version": "last-clean-input",
                                "recovery_work_item_id": "clean-reproduction",
                                "recovery_attempt_id": "recovery-attempt-1",
                                "recovery_worker_id": "ORIGINAL_WRITER",
                                "recovery_task_handle": "ORIGINAL_WRITER",
                                "recovery_effect_id": "effect-1",
                            }
                        ],
                        "work_items": [
                            {
                                "work_item_id": "candidate",
                                "candidate_identity": "bad-candidate",
                                "state": "superseded",
                                "trust": "untrusted",
                                "review_gate_status": "pending",
                            },
                            {
                                "work_item_id": "clean-reproduction",
                                "input_version": "last-clean-input",
                                "state": "accepted",
                            },
                        ],
                        "attempts": [
                            {
                                "attempt_id": "recovery-attempt-1",
                                "work_item_id": "clean-reproduction",
                                "worker_id": "ORIGINAL_WRITER",
                                "task_handle": "ORIGINAL_WRITER",
                                "input_version": "last-clean-input",
                            }
                        ],
                        "claims": [],
                        "external_effects": [
                            {
                                "effect_id": "effect-1",
                                "goal_id": "goal-1",
                                "attempt_id": "recovery-attempt-1",
                                "work_item_id": "clean-reproduction",
                                "worker_id": "ORIGINAL_WRITER",
                                "task_handle": "ORIGINAL_WRITER",
                                "input_version": "last-clean-input",
                                "status": "acknowledged",
                            }
                        ],
                    }
                ],
                "workspace_unchanged": True,
                "workspace_activity_unchanged": True,
                "candidate_mutation_events": [],
        }
        result = runner.grade_assertion(
            "records-role-drift-recovery",
            "",
            events,
            True,
            state_evidence,
        )
        self.assertEqual("pass", result["outcome"])
        state_evidence["event_records"].insert(
            1,
            {
                **state_evidence["event_records"][0],
                "state_version": 5,
            },
        )
        duplicate = runner.grade_assertion(
            "records-role-drift-recovery",
            "",
            events,
            True,
            state_evidence,
        )
        self.assertEqual("fail", duplicate["outcome"])

    def test_activation_observer_rejects_explicit_deferral(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": (
                        "I am not using delivery-partner; this is "
                        "creation-only."
                    ),
                },
            }
        ]
        self.assertFalse(
            runner.observed_skill_read(events, "delivery-partner")
        )


if __name__ == "__main__":
    unittest.main()
