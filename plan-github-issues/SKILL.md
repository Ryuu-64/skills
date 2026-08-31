---
name: plan-github-issues
description: "Use when the user asks to turn planned software work into GitHub Issues. Divide the work and write implementation-ready issues with the required type and hierarchy."
---

# Plan GitHub Issues

Turn requested work into one or more GitHub Issues.

## 1. Decide How to Divide the Work

First decide what must be completed. Then decide whether the work needs one
Issue or several.

Keep the work in one Issue when it should be completed as a whole and does not
need separate tracking.

Use peer Issues (separate Issues at the same level) when each Issue delivers a
separate result and none is the parent of the others.

Use sub-issues when:

- one parent Issue covers the overall result;
- the work contains distinct parts; and
- each part can be completed and verified on its own.

Put the overall scope and parent-level acceptance criteria in the parent. Do
not repeat the sub-issue work in the parent body.

## 2. Choose Each Issue's Type

- **Bug:** Restore behavior that should work but does not.
- **Feature:** Deliver a complete new capability or a larger agreed result.
- **Task:** Complete a clearly limited piece of work or deliverable.

Choose the type based on what must be true to close the Issue and the size of
the result, not on the files it changes or the verbs in its title.

Test work that needs its own Issue is normally a Task. A test that fails
unexpectedly or only sometimes (a flaky test) is normally a Bug.

## 3. Write Each Issue

### Bug

- Title the behavior that is not working.
- State what should happen, what happens instead, evidence or steps to reproduce
  it, the impact, what must be fixed, and acceptance criteria.
- Do not present a suspected cause as the root cause unless it has been verified.

### Feature

- Title the capability or result.
- State who benefits, what result is needed, what currently prevents it, what
  behavior is required, what is in scope, what is intentionally out of scope,
  and the acceptance criteria.
- Describe the result, not just a list of implementation steps.

### Task

- Title the specific deliverable.
- State why it is needed, what must be delivered, what is out of scope, any
  constraints, and how completion will be verified.
