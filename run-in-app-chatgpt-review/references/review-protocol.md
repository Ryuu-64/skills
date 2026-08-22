# ChatGPT Review Protocol

Use these patterns as starting points. Adapt them to the user's language and the actual evidence; do not paste placeholders or claim checks that did not run.

## Initial review request

> 已完成，请检查 PR #<number> 的最终提交 `<head>`，base `<base>`。这次主要完成了 <brief changes>。已验证 <passed checks>；<incomplete checks or known baseline failures>。请按这个 exact head 的最终 diff 复审，给出具体可执行的问题；如果没有 P0/P1/P2 阻塞，请明确回复“代码审查通过”。

Keep this to one compact paragraph unless the reviewer needs a product contract or rollout constraint to interpret the diff correctly.

## Follow-up after fixes

> 上轮的 <count> 个问题已经处理：<short mapping from finding to fix>。新提交是 `<new head>`，base `<base>`；相关验证为 <checks>。请按新提交复审，确认旧问题是否关闭并检查是否引入新问题；若无阻塞，请明确回复“代码审查通过”。

Always provide the new head. Do not rely on “latest commit” when the exact SHA is available.

## Product-constraint disagreement

> 这项行为是用户明确批准的产品要求：<constraint>。我核查后认为真正需要修复的是 <implementation defect or implicit authority>，因此保留产品行为，并将例外收窄为 <explicit, minimal, verifiable contract>。请按这个既定产品约束复核实现；如果仍有实现层风险，请指出具体路径和失败场景。

Do not use deference as evidence. Show the authoritative requirement and the concrete guard that enforces it.

## Stale or unsupported finding

> 我按你引用的路径在 `<head>` 复核：<concise evidence>. 该问题属于 <stale/unsupported>，当前实现由 <test or invariant> 覆盖。请确认是否还有当前提交上可复现的路径；如果没有，请继续检查其他实现问题。

## Final rebase review

> 已 rebase 到当前 main `<base>`，最终 head 为 `<head>`，PR 当前 <state/mergeability>。rebase 后重新通过 <checks>，没有未提交修改。请只按这组 exact head/base 做最终复核；若没有新的 actionable blocker，请明确回复“代码审查通过”。

## Interpreting the response

Accept:

- explicit approval tied to the current head;
- no actionable blocker in the same completed response;
- historical threads clearly described as already fixed or non-current.

Continue the loop:

- any concrete current-head defect;
- approval qualified by an unresolved P0/P1/P2 issue;
- review of an older head;
- a response that only promises to inspect;
- a still-running deep-review activity.

Pause and report:

- login or repository-access requirement that needs user action;
- a request to expose secrets or private auth material;
- an external service failure that prevents review after the single bounded recovery query defined in `SKILL.md`;
- a finding whose resolution would materially change an explicit user product decision and cannot be settled from authoritative local context.

## Browser interaction notes

- Reuse the existing signed-in in-app ChatGPT tab when possible.
- Before filling the composer or clicking a labeled review action, use the ChatGPT fast path's single lightweight state query. Do not take a full DOM snapshot unless the control cannot otherwise be identified.
- Target the chat textbox and labeled review actions by role/name.
- Treat model-generated action buttons as part of the review only when their label clearly matches the submitted audit.
- Wait for generation to finish; an active stop button or activity dialog usually means the answer is incomplete.
- Preserve the approved conversation only after the loop finishes.
