# Repair and Completion

The repair scope must correspond to the root cause established by the diagnostic probes. Do not opportunistically refactor, replace the approach, or change adjacent logic because it "might fix" the problem.

## Complete the Repair

Before declaring completion:

1. Grep for and remove every `[DEBUG-...]` log.
2. Rerun the feedback loop used for reproduction.
3. Run the complete test suite and any relevant performance checks.

## Route Follow-up

1. Ask what could prevent this bug.
2. Hand architecture problems to `improve-codebase-architecture`.
3. For stable failure patterns, constraints, operating rules, performance conclusions, or troubleshooting records, use `durable-context-sync` to route persistence when the destination is unclear, and `durable-docs-writing` when the destination is known.
