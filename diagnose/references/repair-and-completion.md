# Repair

The repair scope must correspond to the root cause established by the diagnostic probes. Do not opportunistically refactor, replace the approach, or change adjacent logic because it "might fix" the problem.

## Verify the Repair

After applying the repair:

1. Grep for and remove every `[DEBUG-...]` log.
2. Rerun the feedback loop used for reproduction.
