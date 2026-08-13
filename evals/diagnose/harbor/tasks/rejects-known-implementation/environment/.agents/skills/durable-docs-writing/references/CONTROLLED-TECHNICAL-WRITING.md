# Controlled Technical Writing

Use this reference before drafting an already selected runbook, how-to, or reference page when readers must execute an operation, interpret a command/API/state, or avoid a costly misunderstanding. It controls execution-facing expression; it does not choose ownership, placement, source facts, or document shape.

## Scope and evidence boundary

This protocol is a scoped writing aid informed by controlled-language research. It is not ASD-STE100 compliance, a controlled-English dictionary, a Chinese translation of English word-count limits, or evidence that a shorter document is more correct or easier to understand.

Do not enable it by default for public articles, ADRs, design/architecture arguments, ordinary internal explanations, or a request to “make this shorter.” Preserve the document's language and reader expectations. For an ADR or design document, keep alternatives, tradeoffs, uncertainty, and rationale in their own shape instead of forcing a procedure.

## Drafting protocol

1. **Freeze facts before style.** Read the approved source facts and target context. List the exact commands, paths, API names, headers, error text, numbers, state names, and qualifiers that must remain literal. If any source fact is missing or unstable, stop rather than improve its wording.
2. **Use one term for one concept.** Reuse the target's established name for an actor, resource, state, and operation. Do not rotate between near-synonyms when they could make a reader wonder whether the object changed.
3. **Name who acts.** For each executable step, identify the responsible role or system unless an established local convention makes the actor unambiguous. Imperative commands must not hide a handoff between different actors.
4. **Separate condition, action, and result.** Put preconditions before the action. Put the expected observable result after it. Keep stop, escalation, and rollback conditions separate from the success path.
5. **Give each procedural step one primary action.** Split a chain when a reader must verify, decide, or hand off between actions. Do not split merely to satisfy a sentence metric; a short coherent command plus its required argument is still one action.
6. **Preserve meaning before simplification.** Keep negation, scope, numbers, uncertainty, exceptions, approval gates, `pass` / `fail` / `blocked` / `skipped` / `unknown`, and all fixed literals exactly as supplied. Do not turn a conditional claim into a guarantee.

## Shape-specific patterns

### Runbook or how-to

Use a scan-friendly sequence such as:

```markdown
## Preconditions

- **Actor:** <role or system>
- <condition and required evidence>

## Steps

1. <Actor> runs `<exact command>`.

## Expected result

- <observable state, response, or output>

## Stop, escalation, or rollback

- If <condition>, stop. <Actor> runs `<exact rollback command>` or escalates to <owner>.
```

Keep background rationale outside the execution path or link to the appropriate design/ADR page. Do not hide a mandatory precondition in a later note.

### Reference

Make repeat lookup easy. For each API, command, field, or state entry, state only the applicable facts:

```markdown
## `<literal name>`

- **Applies when:** <precondition or scope>
- **Actor and action:** <caller/system> sends or runs `<literal>`.
- **Expected result:** <response, state, or value>
- **Stop or failure condition:** <exact error, limit, or next action>
```

Do not invent a procedural flow when the reference only defines a field or state. When it does define an action, retain the action's actor, preconditions, result, and failure boundary.

## Self-review

Before finishing, verify:

- Every exact command, API name, error text, number, path, header, and state label survives unchanged.
- The responsible actor, precondition, primary action, expected result, and stop/rollback condition can be found without inference where the fact applies.
- The text preserves qualifiers and the distinction among `pass`, `fail`, `blocked`, `skipped`, and `unknown`.
- No request outside the approved target was written, and no style rule was used as a substitute for source verification.

Do not claim improvement from sentence length, semicolon count, passive-voice count, word lists, or any other style counter. Use task accuracy, literal preservation, and whether a reader can execute or look up the stated contract as the relevant checks.
