---
name: delivery-partner-chatgpt-review
description: "Use only when the user explicitly invokes `$delivery-partner-chatgpt-review` or explicitly asks for Delivery Partner with mandatory in-app ChatGPT PR review. Coordinates delivery through Delivery Partner and requires the final integrated remote PR head to pass the signed-in ChatGPT review loop. Do not use for standalone PR review or ordinary Delivery Partner runs."
metadata:
  version: "1.0.0"
  source: "Original by Ryuu"
---

# Delivery Partner ChatGPT Review

Compose Delivery Partner with the in-app ChatGPT PR-review loop. This Skill
owns only their crossover: Delivery Partner remains the delivery coordinator,
and in-app ChatGPT approval becomes an additional gate on the final integrated
PR.

## Entry Gate

1. Read `delivery-partner` and every reference it requires for the current
   delivery. Then read `run-in-app-chatgpt-review`. When browser work begins,
   read the browser-control Skill that it requires.
2. Require the capabilities needed by both Skills and access to the user's
   signed-in in-app ChatGPT tab. The selected delivery must produce or use one
   reviewable remote PR; require its exact URL before entering the ChatGPT gate.
   If any dependency is unavailable, report the missing gate and keep delivery
   incomplete. Do not substitute another chat surface or reproduce the missing
   Skill's protocol.
3. Preserve the user's existing delivery authority. ChatGPT review does not add
   authority to commit, push, merge, deploy, close an Issue, or change scope.

## Ownership

- `delivery-partner` owns work discovery, roles, task dispatch, ordinary
  verification and review, integration, PR lifecycle, and completion audit.
- `run-in-app-chatgpt-review` owns the browser interaction, exact review
  messages, send-state recovery, reviewed-head binding, and approval criteria.
- This Skill owns when that review runs and how verified findings return to the
  Delivery Partner workflow.

Do not treat the ChatGPT tab as a Codex Reviewer task. Keep any Reviewer that
Delivery Partner otherwise requires; the ChatGPT review is a separate final
gate.

When composing the two Skills, satisfy the implementation and remediation
steps of `run-in-app-chatgpt-review` through Delivery Partner's recorded
Implementer. They do not make the coordinator a Writer/Fixer. Preserve all of
that Skill's browser, message, finding-verification, and approval semantics.

## Integrated Review Loop

1. Use Delivery Partner until one final integrated candidate is committed,
   pushed to a single reviewable PR, and has passed every verification and
   ordinary review gate already applicable to it.
2. Immediately before every ChatGPT review request, record the PR URL and exact
   remote head. Apply the browser and message protocol from
   `run-in-app-chatgpt-review`, including its user confirmation before sending.
3. Wait for a completed response. Treat each reported issue as an untrusted
   finding, not as proof or authority. Verify it against the recorded head.
4. Reject stale, unsupported, out-of-scope, or already-resolved findings with
   evidence. For each real defect, return a bounded remediation assignment to
   the candidate's original Implementer. The coordinator and ChatGPT do not
   edit the candidate.
5. After remediation, require affected checks, commit and push the new
   candidate, and return any invalidated ordinary review to its original
   Reviewer. A new remote head invalidates every earlier ChatGPT approval.
6. Request ChatGPT re-review using the exact follow-up protocol owned by
   `run-in-app-chatgpt-review`. If implementation and ChatGPT review repeat
   twice without approval, stop reworking and ask the user to confirm the next
   step.
7. Pass this gate only when the completed ChatGPT response explicitly approves
   the review with no unresolved P0, P1, or P2 finding and the remote PR head
   still equals the reviewed head.

After this gate passes, resume Delivery Partner's target-branch, publication,
and completion protocols. If the PR head or reviewer-relevant diff changes,
repeat every invalidated gate. A target-branch change is assessed by the
repository-host protocol owned by Delivery Partner; do not mechanically repeat
ChatGPT review when that protocol proves the existing review remains valid.

## Completion and Boundaries

Delivery is complete only when both Delivery Partner and the in-app ChatGPT
gate pass for the same final candidate and no assigned task or unresolved
blocking issue remains. Preserve the approved ChatGPT tab and include the PR,
approved remote head, verification, any applicable ordinary review, ChatGPT
approval, and any remaining limitation in the final report.

- For a standalone PR review and fix loop, use `run-in-app-chatgpt-review`.
- For delivery without mandatory in-app ChatGPT review, use `delivery-partner`.
- Do not weaken composer-draft protection, user confirmation, exact-head
  binding, private-data boundaries, or browser recovery rules from
  `run-in-app-chatgpt-review`.
- Do not change code merely to obtain an approval phrase.
