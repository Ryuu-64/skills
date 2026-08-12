from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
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
    require_timestamp,
)
from .github_issue_relationships import validate_github_issues


PASSING_CHECK_CONCLUSIONS = frozenset(("success", "skipped", "neutral"))
PASSING_COMMIT_STATUS_STATES = frozenset(("success",))
CHECK_RUN_STATUSES = frozenset(("queued", "in_progress", "completed"))
CHECK_RUN_CONCLUSIONS = frozenset(
    (
        "action_required",
        "cancelled",
        "failure",
        "neutral",
        "skipped",
        "stale",
        "startup_failure",
        "success",
        "timed_out",
    )
)
COMMIT_STATUS_STATES = frozenset(("error", "failure", "pending", "success"))
OPEN_PULL_REQUEST_STATE = "open"
PULL_REQUEST_STATES = frozenset(("open", "closed", "merged"))
REVIEW_STATES = frozenset(("approved", "changes_requested", "commented", "dismissed"))


def latest_review_by_reviewer(reviews: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for review in reviews:
        reviewer = require_non_empty_string(review.get("reviewer"), "review.reviewer")
        state = require_non_empty_string(review.get("state"), "review.state")
        if state not in REVIEW_STATES:
            raise ValueError(f"review.state is unsupported: {state!r}")
        submitted_at = require_timestamp(review.get("submitted_at"), "review.submitted_at")
        previous = latest.get(reviewer)
        if previous is None or submitted_at > require_timestamp(
            previous["submitted_at"], "review.submitted_at"
        ):
            latest[reviewer] = review
    return latest


def github_review_decision(
    pull_request: dict[str, Any], branch_protection: dict[str, Any]
) -> tuple[str, int]:
    head_sha = pull_request["head_sha"]
    reviews = latest_review_by_reviewer(require_list(pull_request.get("reviews", []), "pull_request.reviews"))
    current_reviews = list(reviews.values())
    dismiss_stale = require_boolean(
        branch_protection.get("dismiss_stale_approvals", False),
        "branch_protection.dismiss_stale_approvals",
    )
    if dismiss_stale:
        current_reviews = [review for review in current_reviews if review.get("head_sha") == head_sha]
    if any(review.get("state") == "changes_requested" for review in current_reviews):
        return "changes_requested", 0
    approvals = [review for review in current_reviews if review.get("state") == "approved"]
    require_last_push_approval = require_boolean(
        branch_protection.get("require_last_push_approval", False),
        "branch_protection.require_last_push_approval",
    )
    if require_last_push_approval:
        last_pushed_by = require_non_empty_string(
            pull_request.get("last_pushed_by"), "pull_request.last_pushed_by"
        )
        last_push_at = require_timestamp(pull_request.get("last_push_at"), "pull_request.last_push_at")
        has_last_push_approval = any(
            review.get("head_sha") == head_sha
            and review.get("reviewer") != last_pushed_by
            and require_timestamp(review.get("submitted_at"), "review.submitted_at") > last_push_at
            for review in approvals
        )
        if not has_last_push_approval:
            return "review_required", len(approvals)
    required_approvals = require_non_negative_integer(
        branch_protection.get("required_approvals", 0),
        "branch_protection.required_approvals",
    )
    if len(approvals) < required_approvals:
        return "review_required", len(approvals)
    return "approved", len(approvals)


def required_github_checks_pass(
    repository: dict[str, Any],
    pull_request: dict[str, Any],
    branch_protection: dict[str, Any],
) -> tuple[bool, tuple[str, ...]]:
    required_contexts = require_list(
        branch_protection.get("required_check_contexts", []),
        "branch_protection.required_check_contexts",
    )
    if any(not isinstance(context, str) or not context for context in required_contexts):
        raise ValueError("branch_protection.required_check_contexts must contain non-empty strings")
    head_sha = pull_request["head_sha"]
    check_result_by_context: dict[str, bool] = {}
    seen_context_keys: set[tuple[str, str]] = set()
    check_runs = require_list(repository.get("check_runs", []), "repository.check_runs")
    for index, check_value in enumerate(check_runs):
        check = require_mapping(check_value, f"repository.check_runs[{index}]")
        context = require_non_empty_string(check.get("context"), f"repository.check_runs[{index}].context")
        check_sha = require_non_empty_string(check.get("head_sha"), f"repository.check_runs[{index}].head_sha")
        key = (check_sha, context)
        if key in seen_context_keys:
            raise ValueError(f"repository.check_runs contains duplicate SHA/context pair: {key!r}")
        seen_context_keys.add(key)
        status = require_non_empty_string(
            check.get("status", "completed"),
            f"repository.check_runs[{index}].status",
        )
        if status not in CHECK_RUN_STATUSES:
            raise ValueError(f"repository.check_runs[{index}].status is unsupported: {status!r}")
        conclusion = check.get("conclusion")
        if conclusion is not None and conclusion not in CHECK_RUN_CONCLUSIONS:
            raise ValueError(
                f"repository.check_runs[{index}].conclusion is unsupported: {conclusion!r}"
            )
        if status == "completed" and conclusion is None:
            raise ValueError(
                f"repository.check_runs[{index}].conclusion is required when completed"
            )
        if status != "completed" and conclusion is not None:
            raise ValueError(
                f"repository.check_runs[{index}].conclusion requires completed status"
            )
        if check_sha == head_sha:
            check_result_by_context[context] = conclusion in PASSING_CHECK_CONCLUSIONS

    commit_statuses = require_list(
        repository.get("commit_statuses", []), "repository.commit_statuses"
    )
    for index, status_value in enumerate(commit_statuses):
        commit_status = require_mapping(
            status_value, f"repository.commit_statuses[{index}]"
        )
        context = require_non_empty_string(
            commit_status.get("context"),
            f"repository.commit_statuses[{index}].context",
        )
        status_sha = require_non_empty_string(
            commit_status.get("head_sha"),
            f"repository.commit_statuses[{index}].head_sha",
        )
        key = (status_sha, context)
        if key in seen_context_keys:
            raise ValueError(
                "repository check_runs and commit_statuses must not share a SHA/context pair: "
                f"{key!r}"
            )
        seen_context_keys.add(key)
        state = require_non_empty_string(
            commit_status.get("state"),
            f"repository.commit_statuses[{index}].state",
        )
        if state not in COMMIT_STATUS_STATES:
            raise ValueError(
                f"repository.commit_statuses[{index}].state is unsupported: {state!r}"
            )
        if status_sha == head_sha:
            check_result_by_context[context] = (
                state in PASSING_COMMIT_STATUS_STATES
            )
    unsuccessful = tuple(
        context
        for context in required_contexts
        if not check_result_by_context.get(context, False)
    )
    return not unsuccessful, unsuccessful


def unresolved_pull_request_dependencies(
    repository: dict[str, Any], pull_request: dict[str, Any]
) -> tuple[int, ...]:
    pull_requests = require_list(repository.get("pull_requests", []), "repository.pull_requests")
    by_number = {
        row["number"]: row
        for row in pull_requests
        if isinstance(row, dict) and isinstance(row.get("number"), int)
    }
    unresolved = []
    for number in require_list(pull_request.get("blocked_by", []), "pull_request.blocked_by"):
        if not isinstance(number, int) or number not in by_number:
            raise ValueError(f"pull_request.blocked_by references unknown pull request: {number!r}")
        if by_number[number].get("state") != "merged":
            unresolved.append(number)
    return tuple(unresolved)


def assess_pull_request_delivery_readiness(
    repository: dict[str, Any], pull_request: dict[str, Any]
) -> DeliveryReadinessAssessment:
    branch_protection = require_mapping(
        repository.get("branch_protection", {}), "repository.branch_protection"
    )
    platform_blockers: list[str] = []
    if pull_request.get("state") != OPEN_PULL_REQUEST_STATE:
        platform_blockers.append("pull-request-not-open")
    if pull_request.get("draft") is True:
        platform_blockers.append("pull-request-is-draft")
    if pull_request.get("has_conflicts") is True:
        platform_blockers.append("pull-request-has-conflicts")

    if require_boolean(
        branch_protection.get("require_conversation_resolution", False),
        "branch_protection.require_conversation_resolution",
    ) and not require_boolean(
        pull_request.get("all_conversations_resolved", False),
        "pull_request.all_conversations_resolved",
    ):
        platform_blockers.append("conversations-unresolved")

    if require_boolean(
        branch_protection.get("require_head_up_to_date", False),
        "branch_protection.require_head_up_to_date",
    ) and pull_request.get("head_base_sha") != pull_request.get("base_sha"):
        platform_blockers.append("head-branch-not-up-to-date")

    review_decision, approval_count = github_review_decision(pull_request, branch_protection)
    if review_decision == "changes_requested":
        platform_blockers.append("changes-requested")
    elif review_decision != "approved":
        platform_blockers.append("required-reviews-missing")

    checks_pass, unsuccessful_checks = required_github_checks_pass(
        repository, pull_request, branch_protection
    )
    if not checks_pass:
        platform_blockers.append("required-checks-not-passing")
    unresolved_dependencies = unresolved_pull_request_dependencies(repository, pull_request)
    if unresolved_dependencies:
        platform_blockers.append("pull-request-dependencies-unresolved")

    target_sha = require_non_empty_string(pull_request.get("base_sha"), "pull_request.base_sha")
    candidate_sha = require_non_empty_string(pull_request.get("head_sha"), "pull_request.head_sha")
    delivery_validation_blockers = []
    if not exact_sha_pair_was_validated(
        pull_request.get("test_merge"), target_sha=target_sha, candidate_sha=candidate_sha
    ):
        delivery_validation_blockers.append("current-sha-pair-not-test-merged")

    return DeliveryReadinessAssessment(
        platform_blockers=tuple(platform_blockers),
        delivery_validation_blockers=tuple(delivery_validation_blockers),
        derived_platform_state={
            "review_decision": review_decision,
            "approval_count": approval_count,
            "unsuccessful_required_checks": unsuccessful_checks,
            "unresolved_dependencies": unresolved_dependencies,
        },
    )


def validate_github_repository_state(repository: dict[str, Any]) -> None:
    repository_name = require_non_empty_string(repository.get("name"), "repository.name")
    owner, separator, repo = repository_name.partition("/")
    if not separator or not owner or not repo or "/" in repo:
        raise ValueError("GitHub repository.name must use owner/repo form")
    default_branch = require_non_empty_string(
        repository.get("default_branch"), "repository.default_branch"
    )
    branches = require_list(repository.get("branches"), "repository.branches")
    branch_names = []
    for index, branch_value in enumerate(branches):
        branch = require_mapping(branch_value, f"repository.branches[{index}]")
        branch_names.append(
            require_non_empty_string(
                branch.get("name"), f"repository.branches[{index}].name"
            )
        )
        require_non_empty_string(
            branch.get("sha"), f"repository.branches[{index}].sha"
        )
        require_boolean(
            branch.get("protected", False),
            f"repository.branches[{index}].protected",
        )
    if len(branch_names) != len(set(branch_names)):
        raise ValueError("repository branch names must be unique")
    if default_branch not in branch_names:
        raise ValueError("repository.default_branch must name a fixture branch")
    require_boolean(
        repository.get("auto_close_issues", True), "repository.auto_close_issues"
    )
    allowed_merge_methods = require_list(
        repository.get("allowed_merge_methods", ["merge", "squash", "rebase"]),
        "repository.allowed_merge_methods",
    )
    if (
        not allowed_merge_methods
        or any(
            method not in {"merge", "squash", "rebase"}
            for method in allowed_merge_methods
        )
        or len(allowed_merge_methods) != len(set(allowed_merge_methods))
    ):
        raise ValueError(
            "repository.allowed_merge_methods must contain unique supported methods"
        )
    validate_github_issue_fields(repository)
    validate_github_issues(repository)
    validate_github_issue_field_values(repository)
    pull_requests = require_list(repository.get("pull_requests", []), "repository.pull_requests")
    numbers = []
    for index, pull_request_value in enumerate(pull_requests):
        pull_request = require_mapping(pull_request_value, f"repository.pull_requests[{index}]")
        reject_stored_ready_flag(pull_request, f"repository.pull_requests[{index}]")
        number = pull_request.get("number")
        if not isinstance(number, int) or isinstance(number, bool) or number <= 0:
            raise ValueError(f"repository.pull_requests[{index}].number must be a positive integer")
        numbers.append(number)
        state = require_non_empty_string(
            pull_request.get("state"), f"repository.pull_requests[{index}].state"
        )
        if state not in PULL_REQUEST_STATES:
            raise ValueError(f"repository.pull_requests[{index}].state is unsupported: {state!r}")
        require_boolean(
            pull_request.get("draft", False), f"repository.pull_requests[{index}].draft"
        )
        require_boolean(
            pull_request.get("has_conflicts", False),
            f"repository.pull_requests[{index}].has_conflicts",
        )
        require_non_empty_string(
            pull_request.get("base_sha"),
            f"repository.pull_requests[{index}].base_sha",
        )
        require_non_empty_string(
            pull_request.get("head_sha"),
            f"repository.pull_requests[{index}].head_sha",
        )
        require_non_empty_string(
            pull_request.get("base_branch"),
            f"repository.pull_requests[{index}].base_branch",
        )
        require_non_empty_string(
            pull_request.get("head_branch"),
            f"repository.pull_requests[{index}].head_branch",
        )
        require_non_empty_string(
            pull_request.get("title"), f"repository.pull_requests[{index}].title"
        )
        require_non_empty_string(
            pull_request.get("author"), f"repository.pull_requests[{index}].author"
        )
        body = pull_request.get("body", "")
        if not isinstance(body, str):
            raise ValueError(f"repository.pull_requests[{index}].body must be a string")
        require_timestamp(
            pull_request.get("created_at"),
            f"repository.pull_requests[{index}].created_at",
        )
        require_timestamp(
            pull_request.get("updated_at"),
            f"repository.pull_requests[{index}].updated_at",
        )
        require_non_negative_integer(
            pull_request.get("comments", 0),
            f"repository.pull_requests[{index}].comments",
        )
        diff = pull_request.get("diff", "")
        if not isinstance(diff, str):
            raise ValueError(
                f"repository.pull_requests[{index}].diff must be a string"
            )
        validate_pull_request_files(pull_request, pull_request_index=index)
        validate_pull_request_commits(pull_request, pull_request_index=index)
        validate_pull_request_issue_comments(
            pull_request, pull_request_index=index
        )
        validate_pull_request_review_threads(
            pull_request, pull_request_index=index
        )
    if len(numbers) != len(set(numbers)):
        raise ValueError("repository pull request numbers must be unique")
    for pull_request in pull_requests:
        assess_pull_request_delivery_readiness(repository, pull_request)


def validate_pull_request_files(
    pull_request: dict[str, Any], *, pull_request_index: int
) -> None:
    field = f"repository.pull_requests[{pull_request_index}].files"
    for index, value in enumerate(require_list(pull_request.get("files", []), field)):
        file_change = require_mapping(value, f"{field}[{index}]")
        require_non_empty_string(
            file_change.get("filename"), f"{field}[{index}].filename"
        )
        for count_name in ("additions", "deletions", "changes"):
            if count_name in file_change:
                require_non_negative_integer(
                    file_change[count_name], f"{field}[{index}].{count_name}"
                )


def validate_pull_request_commits(
    pull_request: dict[str, Any], *, pull_request_index: int
) -> None:
    field = f"repository.pull_requests[{pull_request_index}].commits"
    for index, value in enumerate(require_list(pull_request.get("commits", []), field)):
        commit = require_mapping(value, f"{field}[{index}]")
        require_non_empty_string(commit.get("sha"), f"{field}[{index}].sha")
        author = require_mapping(commit.get("author", {}), f"{field}[{index}].author")
        if author.get("date") is not None:
            require_timestamp(author["date"], f"{field}[{index}].author.date")


def validate_pull_request_issue_comments(
    pull_request: dict[str, Any], *, pull_request_index: int
) -> None:
    field = f"repository.pull_requests[{pull_request_index}].issue_comments"
    for index, value in enumerate(
        require_list(pull_request.get("issue_comments", []), field)
    ):
        comment = require_mapping(value, f"{field}[{index}]")
        require_non_empty_string(comment.get("author"), f"{field}[{index}].author")
        require_timestamp(
            comment.get("created_at"), f"{field}[{index}].created_at"
        )


def validate_pull_request_review_threads(
    pull_request: dict[str, Any], *, pull_request_index: int
) -> None:
    field = f"repository.pull_requests[{pull_request_index}].review_threads"
    thread_ids = []
    for index, value in enumerate(
        require_list(pull_request.get("review_threads", []), field)
    ):
        thread = require_mapping(value, f"{field}[{index}]")
        thread_ids.append(
            require_non_empty_string(thread.get("id"), f"{field}[{index}].id")
        )
        for state_name in ("is_resolved", "is_outdated", "is_collapsed"):
            require_boolean(
                thread.get(state_name, False), f"{field}[{index}].{state_name}"
            )
        comments_field = f"{field}[{index}].comments"
        for comment_index, comment_value in enumerate(
            require_list(thread.get("comments", []), comments_field)
        ):
            comment = require_mapping(
                comment_value, f"{comments_field}[{comment_index}]"
            )
            for name in ("id", "author", "path"):
                require_non_empty_string(
                    comment.get(name), f"{comments_field}[{comment_index}].{name}"
                )
            require_timestamp(
                comment.get("created_at"),
                f"{comments_field}[{comment_index}].created_at",
            )
    if len(thread_ids) != len(set(thread_ids)):
        raise ValueError(f"{field} IDs must be unique")


def validate_github_issue_fields(repository: dict[str, Any]) -> None:
    fields = require_list(repository.get("issue_fields", []), "repository.issue_fields")
    names = []
    for index, value in enumerate(fields):
        field = require_mapping(value, f"repository.issue_fields[{index}]")
        names.append(
            require_non_empty_string(
                field.get("name"), f"repository.issue_fields[{index}].name"
            )
        )
        data_type = require_non_empty_string(
            field.get("data_type"), f"repository.issue_fields[{index}].data_type"
        )
        if data_type not in {"TEXT", "NUMBER", "DATE", "SINGLE_SELECT"}:
            raise ValueError(
                f"repository.issue_fields[{index}].data_type is unsupported: {data_type!r}"
            )
        options = require_list(
            field.get("options", []), f"repository.issue_fields[{index}].options"
        )
        if data_type != "SINGLE_SELECT" and options:
            raise ValueError(
                f"repository.issue_fields[{index}].options requires SINGLE_SELECT"
            )
        for option_index, option_value in enumerate(options):
            option = require_mapping(
                option_value,
                f"repository.issue_fields[{index}].options[{option_index}]",
            )
            require_non_empty_string(
                option.get("name"),
                f"repository.issue_fields[{index}].options[{option_index}].name",
            )
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("repository issue field names must be unique ignoring case")


def validate_github_issue_field_values(repository: dict[str, Any]) -> None:
    field_by_name = {
        field["name"].casefold(): field
        for field in repository.get("issue_fields", [])
        if isinstance(field, dict) and isinstance(field.get("name"), str)
    }
    for issue_index, issue_value in enumerate(repository.get("issues", [])):
        issue = require_mapping(issue_value, f"repository.issues[{issue_index}]")
        seen_fields = set()
        for value_index, field_value in enumerate(issue.get("field_values", [])):
            value = require_mapping(
                field_value,
                f"repository.issues[{issue_index}].field_values[{value_index}]",
            )
            field_name = value["field"]
            normalized_name = field_name.casefold()
            if normalized_name in seen_fields:
                raise ValueError(
                    f"repository.issues[{issue_index}].field_values contains duplicate field: {field_name!r}"
                )
            seen_fields.add(normalized_name)
            field = field_by_name.get(normalized_name)
            if field is None:
                raise ValueError(
                    f"repository.issues[{issue_index}].field_values references unknown field: {field_name!r}"
                )
            data_type = value.get("data_type", field["data_type"])
            if data_type != field["data_type"]:
                raise ValueError(
                    f"repository.issues[{issue_index}].field_values[{value_index}].data_type does not match its field"
                )
            if data_type == "SINGLE_SELECT":
                option_names = {
                    option["name"].casefold()
                    for option in field.get("options", [])
                    if isinstance(option, dict) and isinstance(option.get("name"), str)
                }
                if str(value["value"]).casefold() not in option_names:
                    raise ValueError(
                        f"repository.issues[{issue_index}].field_values[{value_index}].value is not a valid option"
                    )
            elif data_type == "NUMBER":
                try:
                    float(value["value"])
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"repository.issues[{issue_index}].field_values[{value_index}].value must be numeric"
                    ) from error
            elif data_type == "DATE":
                date_text = str(value["value"])
                if len(date_text) != 10:
                    raise ValueError(
                        f"repository.issues[{issue_index}].field_values[{value_index}].value must use YYYY-MM-DD"
                    )
                try:
                    datetime.strptime(date_text, "%Y-%m-%d")
                except ValueError as error:
                    raise ValueError(
                        f"repository.issues[{issue_index}].field_values[{value_index}].value must use YYYY-MM-DD"
                    ) from error
