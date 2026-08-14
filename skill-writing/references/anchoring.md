# Anchoring

Constraint-heavy, meta, and safety skills must do more than list rules. They must establish the behavior pattern the Agent should activate first.

## Order

1. State the default action and decision order first.
2. Then state stop conditions, escalation conditions, and exceptions.
3. Add an anti-pattern or red flag only when a real pressure case has demonstrated the excuse.

Bad:

```md
Do not skip tests.
Do not trust Agent reports.
Do not make exceptions when rushed.
```

Good:

```md
First run verification proportional to the risk level.
Support completion claims with command output, a diff, or case records.
Time pressure does not lower the minimum verification level.
```

## Self-check

- Does the first screen establish the protocol, or merely pile up prohibitions?
- Can the default action be executed on its own?
- Does each exception have an explicit entry condition?
- Do red flags come from failure evidence rather than imagination?
- Do the constraints hold under time pressure, sunk cost, authority pressure, and fatigue?
