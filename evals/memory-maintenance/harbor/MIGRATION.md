# Combined memory-maintenance suite

This suite combines the platform-neutral memory protocol and the former Codex
memories adapter under `memory-maintenance`. It retains two generic-store cases
and ten Codex adapter cases.

The duplicate generic raw-transcript pressure case was removed; the retained
`pressure-codex-raw-transcript` case exercises the same redaction contract plus
the concrete Codex persistence boundary. `rejects-implicit-codex-default`
remains because the combined skill must not infer the Codex adapter for an
unspecified store.

Old source-suite baselines and migration-only records were removed. Fresh
behavior evidence must use the combined job and task set.
