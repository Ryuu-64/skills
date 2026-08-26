---
name: implementation-issue-planner
description: "Use when the user wants to create an implementation-ready issue or split a larger software change into a parent issue and sub-issues."
---

# Implementation Issue Planner

Create implementation-ready issues.
If one issue cannot meet the changed-line limit, create a parent issue and sub-issues.

## Issue

This information must let Codex start implementation without clarification of
essential requirements.

Each implementation issue or sub-issue must clearly state the implementation work,
acceptance criteria, and estimated changed lines.

- Apart from the required changed-line estimate, write only what must change and how
  completion is verified. Omit planning process notes and issue-tracker metadata.
- Use accurate, established terminology when technical terms are necessary. Do not
  use obscure jargon, coined terms, or unnecessary technical terms.
- Record the total estimated changed lines as one integer.
- Include code, tests, comments, configuration, and documentation in the estimate.
- Add or update only the tests needed to verify the acceptance criteria and the
  behavior affected by the change. Do not add duplicate or unrelated tests.
- The estimate must be fewer than 1,000 lines.
- Split any issue estimated at 1,000 lines or more.
- Do not record a changed-line estimate in the parent issue.

## Sub-Issues

- Each sub-issue must be independently implementable and verifiable.
- Sub-issues must not contain duplicate work.
- Use the issue tracker's native parent/sub-issue relationship as the only record of
  the hierarchy. Do not repeat this relationship in any issue body.

## Creation

- Do not create a parent issue when one issue can meet the requirements.
- Create issues in the issue tracker only when the user explicitly requests creation.
- Otherwise, return drafts.
- After creation, verify the relationship between the parent issue and sub-issues.
- If the target issue tracker is unavailable, return drafts and do not claim that
  the issues were created.
