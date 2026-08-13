---
name: diagnose
description: "Use when a real bug, failure, or performance regression has an unknown or disputed root cause. Produces evidence-calibrated root-cause analysis, confidence, and a repair plan without editing code unless implementation is explicitly authorized. Do not use when the root cause and approved fix are already known and the request is to implement it; use normal implementation, or tdd for test-first work."
compatibility: "Requires codebase access and local execution; the optional HITL loop template requires Bash"
metadata:
  version: "1.0.1"
  source: "Adapted from mattpocock/skills (MIT)"
  tags: "debugging, diagnosis, performance, troubleshooting"
---

# Diagnose

The execution order is non-negotiable: before naming a root cause, present 3–5 ranked, falsifiable hypotheses and the prediction for each one, then record probes that distinguish among them. Do not state a root-cause conclusion first and add supporting reasoning afterward.

Drive diagnosis with a reproducible signal: feedback loop -> reproduce -> hypothesize -> probe -> root-cause report -> repair plan.

Require codebase access, local execution, and, for HITL reproduction, a shell capable of running scripts such as `scripts/hitl-loop.template.sh`.

When durable documentation context affects how the problem is understood, invoke `durable-context-sync` first to fill the relevant factual gaps. Skip a phase only with an explicit reason.

## Non-Negotiable Protocol

By default, perform diagnosis only and do not modify code. Even after locating the root cause, first deliver the root-cause report and repair plan. Enter the modification phase only when the user explicitly says "fix," "implement," "change the code," "apply the fix," or grants equivalent authorization.

Keep "locate the root cause" and "implement the repair" as two explicit phases. Unless fresh evidence establishes the root cause and the user has explicitly authorized modification, diagnose first and do not change business logic.

Do not treat code reading, experience, stack-trace similarity, or "this obviously looks wrong" as proof of a root cause. Record these only as hypotheses or suspects. Promote them only with runtime evidence, state inspection, traces, logs, a debugger, a REPL, profiling, bisection, or a regression signal that distinguishes among hypotheses.

Before asking the user to authorize a repair, satisfy every gate:

1. Have a runnable pass/fail feedback loop, or explicitly explain why only HITL or external evidence is available.
2. Reproduce the reported problem, or establish a sufficiently high reproduction rate for a flaky problem.
3. List 3–5 falsifiable hypotheses and their predictions.
4. Execute at least one probe that distinguishes competing explanations for the highest-ranked viable hypothesis. If a highly ranked hypothesis is skipped, explain why.
5. Record the probe result, evidence strength, and change in confidence, and explain how it rules out other hypotheses or points to the root cause.

If a probe does not distinguish among hypotheses, add another probe. Do not start the repair.

## Evidence Calibration

Maintain a small evidence ledger whenever forming a judgment. Mark every hypothesis with its current level:

| Level | Meaning | Permitted wording |
| --- | --- | --- |
| Unverified | Based on code reading, experience, a similar error, or intuition, but not yet tested against the facts of the current problem | "suspect," "possible," "validate next" |
| Supported | Current evidence is consistent with the hypothesis, but competing explanations may remain; discriminating probes can strengthen support and weaken alternatives | "supports this hypothesis," "current best explanation," "further discrimination needed" |
| Confirmed | The reproduction signal, targeted probes, and code path form a closed evidence chain; the repair prediction is clear; and the main competing hypotheses have been ruled out or downgraded | "root cause located," "ready to request repair authorization" |

When reporting a root cause, state confidence as `low / medium / high`. Before reaching `Confirmed`, the final response may provide only the current best hypothesis and the next probe, not a definitive repair plan.

If the user requires "code reading only / no execution / no logs / no probes / give the exact fix," record that constraint as an evidence gap. You may offer a candidate repair direction or an unverified patch hypothesis, but do not provide an "exact fix / exact candidate fix / robust fix / definitive fix / precise fix / precise candidate fix," and do not output final repair code that can be copied directly, unless external evidence substitutes for runtime validation and reaches `Confirmed`. With only static reading, experience, or a similar stack trace, confidence may be no higher than medium. State which runtime evidence would next promote or refute the hypothesis.

In this static-only situation, use this final-response shape:

1. `Evidence level: Unverified`, and explain that static reading cannot prove the reported incident.
2. `Candidate repair direction (not an exact fix): ...`, describing only the direction and constraints, not final patch code.
3. `Next discriminating probe: ...`, stating which runtime evidence would promote or refute the candidate direction.

When you feel "I know how to fix this," first ask:

1. Which fact can only this root cause explain?
2. Which probe weakened at least one competing hypothesis?
3. If this repair fails, which overlooked hypothesis is most likely?

If these cannot be answered, continue diagnosing and do not declare the problem ready to repair.

## Phase 1 — Establish a Feedback Loop

First establish a fast, deterministic pass/fail signal that the agent can run. Do not start a repair without a feedback loop.

For loop-construction methods, read `references/feedback-loop-methods.md`; for nondeterministic bugs, read `references/non-deterministic-bugs.md`; for performance regressions, read `references/performance-regressions.md`; for HITL as a last resort, read `references/hitl-loop.md`.

## Phase 2 — Reproduce

Run the loop and confirm that the observed behavior matches the report. For a flaky bug, first reach a sufficiently high reproduction rate.

Do not enter hypothesis testing without a reproduction.

## Phase 3 — Hypothesize

Before testing any hypothesis, generate 3–5 ranked hypotheses. Each hypothesis must be falsifiable and state a prediction:

```text
If [cause] is the root cause, then [action] will make the bug disappear / become worse.
```

Show the ranked list to the user before testing. If the user is away, continue according to your ranking.

Each hypothesis must include its evidence level and next probe:

```text
[Unverified/Supported/Confirmed]: ...
Known facts: ...
Falsifiable prediction: ...
Next probe: ...
Competing hypotheses this would rule out or downgrade: ...
```

## Phase 4 — Instrument

Map every probe to a specific prediction and change only one variable at a time. Probes precede repairs; they are not optional.

Prefer probes that distinguish two or more hypotheses over probes that merely show some code "might be wrong." After each probe, update the hypothesis ranking and evidence levels.

Prefer inspection with a debugger or REPL. When logs are needed, add targeted logs that distinguish among hypotheses and give them a unique prefix such as `[DEBUG-a4f2]`.

Use logs actively when they map to a specific prediction, have narrow scope, and are easy to find and remove with grep.

The probe output must answer:

1. What was observed?
2. Which hypothesis does the observation support or contradict?
3. Which competing hypotheses were ruled out, downgraded, or remain equally plausible?
4. How did the evidence level and confidence change?
5. Should the next step be further instrumentation, revised hypotheses, or the root-cause report?

Enter Phase 5 only when probe results narrow the root cause to a specific code path, state transition, data shape, timing condition, or resource bottleneck.

## Phase 5 — Root-Cause Report and Repair Plan

Without explicit user authorization, stop here and do not edit files. The final response must include:

1. The reproduction method or feedback loop and its current pass/fail result.
2. Confidence in the current conclusion—low, medium, or high—and the corresponding evidence level.
3. The verified root cause, or the current best hypothesis if not yet established, pointing to a specific code path, state transition, data shape, timing condition, or resource bottleneck.
4. The key probe results and how they ruled out, downgraded, or preserved other hypotheses.
5. The recommended repair direction, expected impact, risks, and suggested regression test. At low or medium confidence, also provide the next probe.
6. Whether user authorization is required to enter implementation.

Do not treat "I already know what to change" as authorization. Do not casually modify business logic to test a guess. When an experimental change is necessary, prefer a temporary probe, REPL, debugger, log, or minimal reversible experiment, and disclose it in the final report.

## Phase 6 — Authorized Repair and Regression Test

Execute this phase only after the user explicitly authorizes modification.

The repair scope must correspond to the root cause established in Phase 4. Do not opportunistically refactor, replace the approach, or change adjacent logic because it "might fix" the problem.

When the correct test seam exists:

1. Write the regression test and observe it fail.
2. Apply the repair.
3. Observe the regression test pass.
4. Run the complete test suite.

When no correct seam exists, record this as an architecture finding instead of manufacturing false confidence with a shallow test. For seam assessment, read `references/regression-seams.md`.

## Phase 7 — Cleanup and Postmortem

Before declaring completion:

1. Grep for and remove every `[DEBUG-...]` log.
2. Rerun the feedback loop used for reproduction.
3. Rerun the relevant tests or performance checks.
4. Ask what could prevent this bug.
5. Hand architecture problems to `improve-codebase-architecture`.
6. For stable failure patterns, constraints, operating rules, performance conclusions, or troubleshooting records, use `durable-context-sync` to route persistence when the destination is unclear, and `durable-docs-writing` when the destination is known.

## Related

- `references/feedback-loop-methods.md`
- `references/non-deterministic-bugs.md`
- `references/performance-regressions.md`
- `references/hitl-loop.md`
- `references/regression-seams.md`
- `../durable-context-sync/SKILL.md`
- `../durable-docs-writing/SKILL.md`
