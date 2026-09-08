---
name: delivery-partner-chatgpt-review
description: "Use only when the user explicitly requests delivery from existing Issues through Ready pull requests, with ChatGPT as the final reviewer."
metadata:
  version: "2.0.0"
  source: "Original by Ryuu"
---

# Delivery Partner ChatGPT Review

Before taking any delivery action, Delivery Partner MUST read
`delivery-partner/SKILL.md` in full and follow it unchanged except for the
final-review overrides below.

## Final Review

1. Before the PR is marked Ready, it always requires the Delivery Partner
   Reviewer role. Keep that role. The candidate's original Implementer uses its
   own in-app browser and `$run-in-app-chatgpt-review`.
2. Do not create another Codex conversation for the Reviewer. The review takes
   place in the Implementer's existing Codex conversation. Accept it only when
   that Implementer reports the PR, the remote head approved by ChatGPT, and the
   checks it ran. If the required Skill or signed-in browser is unavailable, or
   ChatGPT has not approved the current remote head, delivery is not finished.
3. If the candidate changes after that result, return it to the same Implementer
   and require a new acceptable result.
