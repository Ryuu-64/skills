# Authorized Repair

Enter this phase only after the user explicitly authorizes modification.

The repair scope must correspond to the root cause established by the diagnostic probes. Do not opportunistically refactor, replace the approach, or change adjacent logic because it "might fix" the problem.

When the correct test seam exists:

1. Write the regression test and observe it fail.
2. Apply the repair.
3. Observe the regression test pass.
4. Run the complete test suite.

When no correct seam exists, record this as an architecture finding instead of manufacturing false confidence with a shallow test.

## Cleanup and Postmortem

Before declaring completion:

1. Grep for and remove every `[DEBUG-...]` log.
2. Rerun the feedback loop used for reproduction.
3. Rerun the relevant tests or performance checks.
4. Ask what could prevent this bug.
5. Hand architecture problems to `improve-codebase-architecture`.
6. For stable failure patterns, constraints, operating rules, performance conclusions, or troubleshooting records, use `durable-context-sync` to route persistence when the destination is unclear, and `durable-docs-writing` when the destination is known.
