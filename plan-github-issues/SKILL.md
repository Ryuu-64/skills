---
name: plan-github-issues
description: "Use when writing GitHub Issues."
---

# Plan GitHub Issues

Turn requested work into one or more typed GitHub Issue drafts.

## 1. Decide the Issue Set

Identify the independently closable top-level outcome or outcomes before
deciding how many Issues are needed.

Keep the work in one Issue when it has one completion condition and does not
need independent tracking.

Use peer Issues when the work contains separate outcomes that do not belong to
one shared parent outcome.

Use sub-issues when:

- a parent represents one shared outcome;
- that outcome requires multiple distinct pieces of work; and
- each piece can be implemented and verified independently.

Put the shared scope and parent-level acceptance criteria in the parent. Do not
duplicate sub-issue work in the parent body.

Use a dependency, not a parent/sub-issue relationship, when one independent
Issue must be completed before another.

Do not create a sub-issue for a checklist step. Keep tests, documentation,
configuration, migration, and setup work in the Issue that requires them unless
they need independent implementation and verification.

## 2. Choose Each Issue's Type

Use repository-defined meanings when available. Otherwise:

- **Bug:** Restore accepted behavior that is broken.
- **Feature:** Deliver a coherent capability or larger accepted outcome.
- **Task:** Complete a specific bounded piece of work or deliverable.

Choose the type from the Issue's completion condition and abstraction level,
not from the files it changes or the verbs in its title.

Independently tracked test work is normally a Task. An unexpected failing or
flaky test is normally a Bug.

## 3. Write Each Issue

### Bug

- Title the broken behavior.
- State the expected behavior, observed behavior, evidence or reproduction,
  impact, required repair, and acceptance criteria.
- Do not state an unverified suspected cause as a confirmed root cause.

### Feature

- Title the capability or outcome.
- State the beneficiary, desired outcome, current limitation, required behavior,
  scope, material non-goals, and acceptance criteria.
- Do not replace the outcome with a list of implementation steps.

### Task

- Title the bounded deliverable.
- State the purpose, deliverable, scope limits, constraints, and
  completion verification.
