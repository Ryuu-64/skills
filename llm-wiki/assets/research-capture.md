# Research Capture

Source-backed research SHOULD use `$llm-wiki` to find relevant existing
research. Content from `$llm-wiki` is reference material only.

After completing source-backed research that is worth reusing across tasks, the
current conversation SHOULD dispatch a subagent to capture it with `$llm-wiki`.
The handoff SHOULD include the research question, scope, conclusions, sources,
counterevidence, and unresolved questions. The subagent MUST follow `$llm-wiki`
for repository discovery, redaction, placement, writing, and validation, then
return the changed paths and validation result.
