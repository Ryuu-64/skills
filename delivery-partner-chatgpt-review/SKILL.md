---
name: delivery-partner-chatgpt-review
description: "Use only when the user explicitly invokes `$delivery-partner-chatgpt-review` or explicitly asks for Delivery Partner whose final Reviewer is ChatGPT in the Implementer's in-app browser. Coordinates delivery through Delivery Partner and fulfills that Reviewer role through `$run-in-app-chatgpt-review`. Do not use for standalone PR review or ordinary Delivery Partner runs."
metadata:
  version: "1.1.0"
  source: "Original by Ryuu"
---

# Delivery Partner ChatGPT Review

Use Delivery Partner unchanged except for how its final Reviewer assignment is
fulfilled.

## Reviewer Adapter

1. Read `delivery-partner` and every reference it requires for the current
   delivery.
2. The final integrated PR always requires the Delivery Partner Reviewer role.
   Keep that role, but have the candidate's recorded Implementer—including the
   final integration Implementer—use its own in-app browser and
   `$run-in-app-chatgpt-review`; ChatGPT is the Reviewer.
3. Do not create a separate Codex conversation for that Reviewer. For this
   adapter only, the Codex host rule that would create a Reviewer conversation
   is satisfied inside the recorded Implementer conversation. Implementer and
   Researcher conversation rules remain unchanged.
4. `run-in-app-chatgpt-review` owns the implementation, browser review,
   finding verification, remediation, re-review, and approval protocol. Do not
   copy, reinterpret, or partially reproduce that protocol here.
5. Accept the review result only from the recorded Implementer. Its return must
   identify the PR, the ChatGPT-approved remote head, and the verification
   performed. If the required Skill or signed-in browser capability is
   unavailable, or approval is incomplete, keep the Reviewer result unresolved
   and delivery incomplete.
6. Wherever Delivery Partner would return a changed candidate to the same
   Reviewer, return it to the same recorded Implementer to resume the same
   ChatGPT review loop.

All other Delivery Partner roles, dispatch, verification, integration,
repository-host, and completion rules remain unchanged.

For a standalone PR review use `run-in-app-chatgpt-review`. For delivery without
this Reviewer adapter use `delivery-partner`.
