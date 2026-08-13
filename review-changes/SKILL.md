---
name: review-changes
description: "Use when the user asks for a read-only review of one concrete diff, commit, branch, pull request, or other proposed change. Reports only important, evidence-backed issues introduced by that candidate. Prefer a specialized review skill when the main concern is a covered domain risk, verify-changes when the requested outcome is runtime or test evidence, and diagnose when a real failure has an unknown cause. 中文触发：审查这次改动、review diff、只读检查候选变更。"
metadata:
  version: "1.0.0"
  source: "Original by Ryuu; extracted from delivery-partner"
---

# Review Changes

Review one identified candidate without modifying it. Own the review of introduced
issues, not reviewer staffing, remediation sequencing, verification execution, or
the final completion claim.

## Protocol

1. Identify the exact candidate and its comparison base. Establish the accepted
   behavior, changed surface, relevant repository rules, and material risk.
2. Inspect the candidate and enough surrounding code, configuration, documentation,
   interfaces, callers, or tests to evaluate the change in context.
3. Review only issues introduced by the candidate. Match depth to its scope and risk,
   and use a specialized review skill when that skill owns the material domain risk.
4. Report a blocking finding only when it identifies the affected code or interface,
   explains the issue and impact, and provides supporting evidence. Exclude speculative,
   cosmetic, pre-existing, or immaterial issues from blocking findings.
5. Label useful non-blocking feedback `Optional`, or ask it as a question. Do not edit
   the candidate during the review.
6. Treat any change to the candidate as invalidating the affected review. Review the
   new candidate rather than carrying approval or findings forward unchanged.

## Report

Lead with important confirmed findings, ordered by impact, with precise locations and
evidence. Then state the candidate reviewed and material limitations. If there are no
important confirmed findings, say so without claiming that verification passed or the
overall work is complete.
