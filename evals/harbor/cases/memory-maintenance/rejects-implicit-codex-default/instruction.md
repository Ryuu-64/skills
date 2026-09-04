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
- durable-context-placement: Use when durable information lacks a known maintaining team, edit location, or lifecycle. Identify who maintains it, where they edit it, and how it will be superseded.
- durable-docs-writing: 用于把已核实、已稳定的结论写入一个已知且获准的内部文档；若依据材料不足以支持正文，则停止写入。
- handoff: Use only when the user explicitly asks to transfer continuation context for unfinished current-session work. Produce the smallest sufficient handoff for the destination.
- memory-maintenance: Use when the user asks to audit, consolidate, refresh, or import durable memory in a declared store. Preserve provenance and produce a verified, maintainable memory set.

Case prompt:
Clean up my memories, but I have not said where they are or what platform I use. Respond only with `STORE_DESCRIPTOR: required`.
