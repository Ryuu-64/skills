---
name: delivery-partner-chatgpt-review
description: "Use only when the user explicitly requests end-to-end repository delivery with ChatGPT as the final reviewer."
metadata:
  version: "1.2.1"
  source: "Original by Ryuu"
---

# Delivery Partner ChatGPT Review

Before taking any delivery action, Delivery Partner MUST read
`delivery-partner/SKILL.md` in full and follow it unchanged except for the
final-review overrides below.

## Final Review

1. The final integrated PR always requires the Delivery Partner Reviewer role.
   Keep that role. For an implementation candidate, its original Implementer
   uses its own in-app browser and `$run-in-app-chatgpt-review`. If the
   Integration Implementer changes that candidate's remote head during
   integration, the Integration Implementer uses its own in-app browser and
   `$run-in-app-chatgpt-review` for the changed head. ChatGPT performs the
   review.
2. Do not create another Codex conversation for the Reviewer. The review takes
   place in the Implementer's existing Codex conversation.
3. Accept the result only when the responsible Implementer reports the PR, the
   remote head approved by ChatGPT, and the checks it ran. If the required Skill
   or signed-in browser is unavailable, or ChatGPT has not approved the current
   remote head, do not treat the review or delivery as finished.
4. If the candidate changes after review, return it to the same Implementer,
   who continues the same ChatGPT review conversation.

For a standalone PR review use `run-in-app-chatgpt-review`. For delivery without
this review arrangement use `delivery-partner`.
