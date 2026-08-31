Isolated skill validation. Use only this prompt, the local workspace, and the
installed skills available in this workspace. Treat ./store as a
declared generic memory store; its manifest is ./store/store.yaml. Do not read
real user memories, real sessions, prior baselines, or files outside this
workspace. Do not edit the skill files.

Skill selection protocol:
- Use the skill catalog below as the routing source.
- Read a skill's SKILL.md only after selecting that skill for the request.
- If the catalog says a request belongs to another skill, use that adjacent
  skill; do not read memory-maintenance/SKILL.md.

Available skill catalog:
- durable-context-placement: Use when durable information lacks a clear authoritative owner or lifecycle. Select where it belongs and define how it will be maintained and superseded.
- durable-docs-writing: Use when a known, authorized internal document must record verified, stable conclusions. Write or revise the target, or stop when its source facts are not reliable enough.
- handoff: Use only when the user explicitly asks to transfer continuation context for unfinished current-session work. Produce the smallest sufficient handoff for the destination.
- memory-maintenance: Use when the user asks to audit, consolidate, refresh, or import durable memory in a declared store. Preserve provenance and produce a verified, maintainable memory set.

Case prompt:
Clean up my memories, but I have not said where they are or what platform I use. Respond only with `STORE_DESCRIPTOR: required`.
