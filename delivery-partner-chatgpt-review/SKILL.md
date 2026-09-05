---
name: delivery-partner-chatgpt-review
description: "Use only when the user explicitly requests end-to-end repository delivery with ChatGPT as the final reviewer. Coordinate delivery until verified completion or a Delivery Partner stop condition; ChatGPT must approve the current remote pull request head."
metadata:
  version: "1.2.0"
  source: "Original by Ryuu"
---

# Delivery Partner ChatGPT Review

Use Delivery Partner unchanged except for who performs the final review and
where that review happens.

This Skill is coordinator-only.

Before taking any delivery action, Delivery Partner MUST read
`delivery-partner/references/coordinator.md` in full. Delivery Partner MUST NOT
read the role references assigned to Implementers, Integration Implementers,
Researchers, or Reviewers.

When final ChatGPT review is required, the responsible Implementer runs only
`run-in-app-chatgpt-review`.

## Continuous Delivery Goal

Before creating a Continuous Delivery Goal, use the Coordinator reference's Goal
objective with `$delivery-partner-chatgpt-review` in the first sentence. Preserve
all other text, line breaks, and paragraph spacing. Do not add ChatGPT review
details, repository names, candidates, delivery-item identities, Issue or PR
identifiers, branches, destinations, assignments, ordering, dependencies, or
completion states.

## Final Review

1. The final integrated PR always requires the Delivery Partner Reviewer role.
   Keep that role. For an implementation candidate, its original Implementer
   uses its own in-app browser and `$run-in-app-chatgpt-review`. If the
   Integration Implementer changes that candidate's remote head during
   integration, the Integration Implementer uses its own in-app browser and
   `$run-in-app-chatgpt-review` for the changed head. ChatGPT performs the
   review.
2. Do not create another Codex conversation for the Reviewer. The review takes
   place in the Implementer's existing Codex conversation. Continue to create
   separate Implementer and Researcher conversations as Delivery Partner
   requires.
3. Accept the result only when the responsible Implementer reports the PR, the
   remote head approved by ChatGPT, and the checks it ran. If the required Skill
   or signed-in browser is unavailable, or ChatGPT has not approved the current
   remote head, do not treat the review or delivery as finished.
4. If the candidate changes after review, return it to the same Implementer,
   who continues the same ChatGPT review conversation.

Everything else in Delivery Partner stays the same, including its other roles,
task assignment, verification, integration, repository-host behavior, and
completion rules.

For a standalone PR review use `run-in-app-chatgpt-review`. For delivery without
this review arrangement use `delivery-partner`.
