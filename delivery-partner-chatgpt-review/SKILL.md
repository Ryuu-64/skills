---
name: delivery-partner-chatgpt-review
description: "Use only when the user explicitly requests end-to-end repository delivery with ChatGPT as the final reviewer. Coordinate the work until the current pull request head is approved or a stop condition is reached."
metadata:
  version: "1.1.3"
  source: "Original by Ryuu"
---

# Delivery Partner ChatGPT Review

Use Delivery Partner unchanged except for who performs the final review and
where that review happens.

This Skill is coordinator-only.

Delivery Partner MUST NOT instruct an Implementer or Researcher to load
delivery-partner-chatgpt-review or delivery-partner.

When final ChatGPT review is required, the responsible Implementer runs only
`run-in-app-chatgpt-review`. The user's explicit request for this Skill
authorizes that browser-review workflow.

## Continuous Delivery Goal

Before creating a Continuous Delivery Goal, read `delivery-partner`'s Codex
host adapter and use its Goal objective with `$delivery-partner-chatgpt-review`
in the first sentence. Preserve all other text, line breaks, and paragraph
spacing. Do not add ChatGPT review details, repository names, candidates,
delivery-item identities, Issue or PR identifiers, branches, destinations,
assignments, ordering, dependencies, or completion states.

## Final Review

1. Read `delivery-partner` and every reference it requires for the current
   delivery.
2. The final integrated PR always requires the Delivery Partner Reviewer role.
   Keep that role. The Implementer already responsible for the candidate,
   including the Implementer responsible for final integration, uses its own
   in-app browser and `$run-in-app-chatgpt-review`. ChatGPT performs the review.
3. Do not create another Codex conversation for the Reviewer. The review takes
   place in the Implementer's existing Codex conversation. Continue to create
   separate Implementer and Researcher conversations as Delivery Partner
   requires.
4. Follow `run-in-app-chatgpt-review` continuously through browser review,
   finding checks, fixes, re-review, and approval. A ready review state proceeds
   directly to that Skill's defined message.
5. Accept the result only when the responsible Implementer reports the PR, the
   remote head approved by ChatGPT, and the checks it ran. If the required Skill
   or signed-in browser is unavailable, or ChatGPT has not approved the current
   remote head, do not treat the review or delivery as finished.
6. If the candidate changes after review, return it to the same Implementer,
   who continues the same ChatGPT review conversation.

Everything else in Delivery Partner stays the same, including its other roles,
task assignment, verification, integration, repository-host behavior, and
completion rules.

For a standalone PR review use `run-in-app-chatgpt-review`. For delivery without
this review arrangement use `delivery-partner`.
