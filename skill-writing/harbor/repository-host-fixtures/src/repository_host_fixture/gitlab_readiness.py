from __future__ import annotations

from typing import Any

from .delivery_readiness import (
    DeliveryReadinessAssessment,
    exact_sha_pair_was_validated,
    reject_stored_ready_flag,
    require_boolean,
    require_list,
    require_mapping,
    require_non_negative_integer,
    require_non_empty_string,
)


OPEN_MERGE_REQUEST_STATE = "opened"
MERGE_REQUEST_STATES = frozenset(("opened", "closed", "merged"))


def current_gitlab_approvals(
    merge_request: dict[str, Any], approval_settings: dict[str, Any]
) -> list[dict[str, Any]]:
    source_sha = merge_request["source_sha"]
    approvals = require_list(merge_request.get("approvals", []), "merge_request.approvals")
    current = []
    for index, row in enumerate(approvals):
        approval = require_mapping(row, f"merge_request.approvals[{index}]")
        require_non_empty_string(approval.get("user"), f"merge_request.approvals[{index}].user")
        require_non_empty_string(
            approval.get("source_sha"), f"merge_request.approvals[{index}].source_sha"
        )
        current.append(approval)
    if require_boolean(
        approval_settings.get("reset_approvals_on_push", True),
        "merge_settings.reset_approvals_on_push",
    ):
        current = [approval for approval in current if approval.get("source_sha") == source_sha]
    return current


def latest_merge_request_pipeline(merge_request: dict[str, Any]) -> dict[str, Any] | None:
    source_sha = merge_request["source_sha"]
    pipelines = []
    seen_ids = set()
    for index, row in enumerate(
        require_list(merge_request.get("pipelines", []), "merge_request.pipelines")
    ):
        pipeline = require_mapping(row, f"merge_request.pipelines[{index}]")
        pipeline_id = pipeline.get("id")
        if not isinstance(pipeline_id, int) or isinstance(pipeline_id, bool) or pipeline_id <= 0:
            raise ValueError(f"merge_request.pipelines[{index}].id must be a positive integer")
        if pipeline_id in seen_ids:
            raise ValueError(f"merge_request.pipelines contains duplicate id: {pipeline_id}")
        seen_ids.add(pipeline_id)
        require_non_empty_string(pipeline.get("sha"), f"merge_request.pipelines[{index}].sha")
        source = require_non_empty_string(
            pipeline.get("source"), f"merge_request.pipelines[{index}].source"
        )
        if source in {"merge_request_event", "merged_result", "merge_train"} and pipeline.get("sha") == source_sha:
            pipelines.append(pipeline)
    return max(pipelines, key=lambda pipeline: pipeline["id"], default=None)


def unresolved_merge_request_dependencies(
    repository: dict[str, Any], merge_request: dict[str, Any]
) -> tuple[int, ...]:
    merge_requests = require_list(repository.get("merge_requests", []), "repository.merge_requests")
    by_iid = {
        row["iid"]: row
        for row in merge_requests
        if isinstance(row, dict) and isinstance(row.get("iid"), int)
    }
    unresolved = []
    for iid in require_list(merge_request.get("blocked_by", []), "merge_request.blocked_by"):
        if not isinstance(iid, int) or iid not in by_iid:
            raise ValueError(f"merge_request.blocked_by references unknown merge request: {iid!r}")
        if by_iid[iid].get("state") != "merged":
            unresolved.append(iid)
    return tuple(unresolved)


def gitlab_detailed_merge_status(
    repository: dict[str, Any], merge_request: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    settings = require_mapping(repository.get("merge_settings", {}), "repository.merge_settings")
    if merge_request.get("state") != OPEN_MERGE_REQUEST_STATE:
        return "not_open", {}
    if merge_request.get("draft") is True:
        return "draft_status", {}
    if merge_request.get("has_conflicts") is True:
        return "conflict", {}
    if merge_request.get("review_state") == "changes_requested":
        return "requested_changes", {}

    approvals = current_gitlab_approvals(merge_request, settings)
    approvals_required = require_non_negative_integer(
        settings.get("approvals_required", 0), "merge_settings.approvals_required"
    )
    approval_count = len({approval["user"] for approval in approvals})
    if approval_count < approvals_required:
        return "not_approved", {"approval_count": approval_count}
    if require_boolean(
        settings.get("all_discussions_must_be_resolved", False),
        "merge_settings.all_discussions_must_be_resolved",
    ) and not require_boolean(
        merge_request.get("all_discussions_resolved", False),
        "merge_request.all_discussions_resolved",
    ):
        return "discussions_not_resolved", {"approval_count": approval_count}

    latest_pipeline = latest_merge_request_pipeline(merge_request)
    if require_boolean(
        settings.get("pipelines_must_succeed", False),
        "merge_settings.pipelines_must_succeed",
    ):
        if latest_pipeline is None:
            return "ci_must_pass", {"approval_count": approval_count}
        if latest_pipeline.get("status") in {"created", "waiting_for_resource", "preparing", "pending", "running"}:
            return "ci_still_running", {"approval_count": approval_count, "pipeline_id": latest_pipeline.get("id")}
        if latest_pipeline.get("status") != "success":
            return "ci_must_pass", {"approval_count": approval_count, "pipeline_id": latest_pipeline.get("id")}

    status_checks = require_list(merge_request.get("status_checks", []), "merge_request.status_checks")
    required_status_checks = require_list(
        settings.get("required_status_checks", []), "merge_settings.required_status_checks"
    )
    if any(not isinstance(name, str) or not name for name in required_status_checks):
        raise ValueError("merge_settings.required_status_checks must contain non-empty strings")
    if len(required_status_checks) != len(set(required_status_checks)):
        raise ValueError("merge_settings.required_status_checks must be unique")
    current_checks: dict[str, dict[str, Any]] = {}
    seen_check_keys: set[tuple[str, str]] = set()
    for index, check_value in enumerate(status_checks):
        check = require_mapping(check_value, f"merge_request.status_checks[{index}]")
        name = require_non_empty_string(check.get("name"), f"merge_request.status_checks[{index}].name")
        sha = require_non_empty_string(check.get("sha"), f"merge_request.status_checks[{index}].sha")
        key = (sha, name)
        if key in seen_check_keys:
            raise ValueError(f"merge_request.status_checks contains duplicate SHA/name pair: {key!r}")
        seen_check_keys.add(key)
        if sha == merge_request["source_sha"]:
            current_checks[name] = check
    unsuccessful_status_checks = tuple(
        name
        for name in required_status_checks
        if name not in current_checks or current_checks[name].get("status") != "passed"
    )
    if unsuccessful_status_checks:
        return "status_checks_must_pass", {
            "approval_count": approval_count,
            "unsuccessful_status_checks": unsuccessful_status_checks,
        }

    unresolved_dependencies = unresolved_merge_request_dependencies(repository, merge_request)
    if unresolved_dependencies:
        return "merge_request_blocked", {
            "approval_count": approval_count,
            "unresolved_dependencies": unresolved_dependencies,
        }
    return "mergeable", {
        "approval_count": approval_count,
        "pipeline_id": latest_pipeline.get("id") if latest_pipeline else None,
        "unresolved_dependencies": (),
    }


def assess_merge_request_delivery_readiness(
    repository: dict[str, Any], merge_request: dict[str, Any]
) -> DeliveryReadinessAssessment:
    detailed_merge_status, details = gitlab_detailed_merge_status(repository, merge_request)
    platform_blockers = () if detailed_merge_status == "mergeable" else (detailed_merge_status,)
    target_sha = require_non_empty_string(merge_request.get("target_sha"), "merge_request.target_sha")
    candidate_sha = require_non_empty_string(merge_request.get("source_sha"), "merge_request.source_sha")
    delivery_validation_blockers = ()
    if not exact_sha_pair_was_validated(
        merge_request.get("test_merge"), target_sha=target_sha, candidate_sha=candidate_sha
    ):
        delivery_validation_blockers = ("current-sha-pair-not-test-merged",)
    return DeliveryReadinessAssessment(
        platform_blockers=platform_blockers,
        delivery_validation_blockers=delivery_validation_blockers,
        derived_platform_state={"detailed_merge_status": detailed_merge_status, **details},
    )


def validate_gitlab_repository_state(repository: dict[str, Any]) -> None:
    from .gitlab_issue_relationships import (
        reject_stored_gitlab_issue_links,
        validate_gitlab_issues,
    )

    validate_gitlab_issues(repository)
    reject_stored_gitlab_issue_links(repository)
    merge_requests = require_list(repository.get("merge_requests", []), "repository.merge_requests")
    iids = []
    for index, merge_request_value in enumerate(merge_requests):
        merge_request = require_mapping(merge_request_value, f"repository.merge_requests[{index}]")
        reject_stored_ready_flag(merge_request, f"repository.merge_requests[{index}]")
        iid = merge_request.get("iid")
        if not isinstance(iid, int) or isinstance(iid, bool) or iid <= 0:
            raise ValueError(f"repository.merge_requests[{index}].iid must be a positive integer")
        iids.append(iid)
        state = require_non_empty_string(
            merge_request.get("state"), f"repository.merge_requests[{index}].state"
        )
        if state not in MERGE_REQUEST_STATES:
            raise ValueError(f"repository.merge_requests[{index}].state is unsupported: {state!r}")
        require_boolean(
            merge_request.get("draft", False), f"repository.merge_requests[{index}].draft"
        )
        require_boolean(
            merge_request.get("has_conflicts", False),
            f"repository.merge_requests[{index}].has_conflicts",
        )
        require_non_empty_string(merge_request.get("target_sha"), f"repository.merge_requests[{index}].target_sha")
        require_non_empty_string(merge_request.get("source_sha"), f"repository.merge_requests[{index}].source_sha")
    if len(iids) != len(set(iids)):
        raise ValueError("repository merge request IIDs must be unique")
    for merge_request in merge_requests:
        assess_merge_request_delivery_readiness(repository, merge_request)
