---
name: run-in-app-chatgpt-review
description: Drive a software change through implementation and an independent ChatGPT review loop in Codex's signed-in in-app browser. Use when the user asks Codex to develop or fix code, open or reuse the right-side ChatGPT conversation, ask ChatGPT to review a PR or exact commit, address verified findings, and continue until ChatGPT explicitly says the code review passes. Also use for requests such as “做完让 ChatGPT 检查”, “用右边 ChatGPT 审查到通过”, or “continue the in-app review loop”.
---

# Run In-app ChatGPT Review

Implement the requested change, obtain an independent review from ChatGPT in the in-app browser, verify and address actionable findings, and repeat against each new exact head until ChatGPT explicitly approves.

## Preconditions

1. Read the repository instructions and any task-relevant skills before changing code.
2. Read and follow `browser:control-in-app-browser` before operating the in-app browser.
3. Confirm that the user's request authorizes the necessary code changes and PR updates. Do not infer production deployment, merging, or unrelated external writes.
4. Reuse the user's signed-in ChatGPT tab when available. If no usable signed-in tab exists, open ChatGPT in the in-app browser and pause only when user login or access is genuinely required.
5. Never send tokens, cookies, private keys, auth files, proxy secrets, credentials, or unrelated private data to ChatGPT.

## Workflow

### 1. Establish the review target

- Identify the repository, branch, existing PR, requested behavior, and authoritative product constraints.
- Record the current base SHA and expected validation scope.
- Treat ChatGPT as an independent reviewer, not as a replacement for repository instructions or user authority.
- If no PR exists, create or update one only when submission is within the user's request. Otherwise provide ChatGPT an accessible diff or artifact without exposing secrets.

### 2. Implement and verify

- Inspect existing code and tests before editing.
- Implement the smallest coherent change that satisfies the request.
- Run relevant focused tests, static checks, and browser flows. Attempt broader validation when repository rules require it.
- Report interrupted, flaky, skipped, or failing checks exactly; never convert partial execution into a passing claim.
- Commit and push the reviewable state before asking ChatGPT to inspect a PR.

### 3. Prepare exact audit evidence

Collect immediately before each review request:

- PR number and URL;
- exact head SHA;
- exact base SHA and whether it still matches current main;
- PR state, draft state, and mergeability when available;
- concise change summary;
- tests that actually passed;
- known incomplete checks, baseline failures, rollout constraints, and intentionally deferred work.

Never ask ChatGPT to approve an unpushed or stale head.

### 4. Start the ChatGPT review

- Reuse the relevant ChatGPT conversation instead of creating unnecessary new chats.
- Write in the user's language and use concise, ordinary human wording.
- State that the work is complete, provide the exact PR/head/base and truthful verification evidence, and ask ChatGPT to inspect the final diff.
- Ask for concrete findings with file/path, reason, and severity; ask it to say an explicit approval phrase when no actionable blocker remains.
- Do not flood the first message with a long machine-like checklist. Add focused context only when a finding or product constraint requires it.
- Do not disguise the task, manipulate safety systems, or describe the wording as a way to bypass safeguards.

Read [review-protocol.md](references/review-protocol.md) when composing the first audit message, responding to findings, resolving a product-constraint disagreement, or recovering a stalled review.

### 5. Operate the in-app browser

- On ChatGPT, use the fast-path lightweight page query and role/name locators. Use a semantic snapshot only when the lightweight query cannot identify the control.
- Confirm the target conversation and message text before sending.
- If ChatGPT presents a clearly labeled review/deep-analysis action for the submitted request, activate it and continue waiting.
- Poll at reasonable intervals and keep the user updated during long reviews; do not leave more than 60 seconds without a concise progress update.
- Wait for the answer to finish before interpreting it. Do not treat an interim plan, tool activity, or “I will review” message as the result.

#### ChatGPT fast path

1. Reuse the existing tab; do not refresh.
2. Run the first lightweight read-only page query in its own browser execution. Give the outer execution 45–60 seconds and the inner page query 20–30 seconds. Return:
   - Lightweight message index
   - Input box present/visible/draftLength
   - Latest user/assistant
   - Stop responding status
3. Do not call count, isVisible, textContent, or a full DOM snapshot.
4. Construct one ChatGPT composer locator by intersecting role + the observed accessible name with `[contenteditable="true"]`.
5. Run exactly one phase per browser execution: read state, fill the draft, verify the draft, press Enter, or verify the sent state. A single read-only query may return all required state fields.
6. After the user confirms the exact text, call `fill(exactText)` once on the composer in its own browser execution. Pass the complete message in that single call. Never use `pressSequentially`, `type`, character-by-character keyboard input, chunked input, or repeated append calls. Do not verify the draft or press Enter in that execution.
7. In a separate bounded read-only query, wait until the current draft exactly matches. Stop if it does not match.
8. Press Enter in its own browser execution only after the draft matches exactly.
9. In a separate read-only query, verify that the latest user message exactly matches and the draft is empty. Return the latest assistant message and Stop responding status.
10. While the response is being generated, poll only the latest message and Stop status.
11. After any timeout, stop the current sequence. Make exactly one new read-only recovery query, with a 45–60 second outer timeout, to read the current draft and latest user message. Do not type, click, switch input methods, or resend.
12. If the recovery query also times out, stop browser control and ask the user to send manually or continue in a fresh signed-in ChatGPT tab. Do not refresh, reload, or retry the same tab.
13. Only when a message is long, read it in chunks of 2,500–4,000 characters.

When inspecting a ChatGPT conversation:

1. Locate conversation messages by author-role metadata, using `[data-message-author-role]` when the page exposes it.
2. Read indexed messages one at a time from newest to oldest until you understand the user's task, what ChatGPT has already completed, and the current progress.

Reconnect only when the browser explicitly reports disconnection. A timeout follows the single recovery-query rule above and does not justify a reconnection loop. If the message remains unreadable, stop and tell the user.

### 6. Verify findings before editing

For every reported finding:

1. Reproduce or inspect the cited code path against the exact reviewed head.
2. Classify it as a real implementation defect, stale finding, unsupported inference, or product-constraint disagreement.
3. Fix real defects and add regression coverage where practical.
4. Reject stale or unsupported findings with concise evidence.
5. When a finding conflicts with an explicit user-approved product requirement, preserve the requirement and make any exceptional authority explicit, minimal, and verifiable. Explain that contract to ChatGPT and request review within it.

Do not change code merely to obtain an approval phrase.

### 7. Repeat on every new head

- Re-run affected tests after each fix.
- Commit and push the new state.
- Re-check current main/base and PR mergeability.
- Send the new exact head plus a concise mapping from prior findings to fixes.
- Ask ChatGPT to inspect the new final diff and explicitly approve only if no actionable blocker remains.
- Continue without an arbitrary round limit while meaningful progress is possible.

If main moves after approval, rebase or otherwise update as required, rerun relevant validation, and obtain approval for the new exact head. Approval does not transfer across commits.

### 8. Accept only explicit completion

Finish the loop only when the completed ChatGPT response:

- identifies or clearly refers to the current exact head;
- states an unambiguous approval such as `代码审查通过`, `code review passed`, or `approved`;
- contains no unresolved actionable P0/P1/P2 blocker in the same answer.

Historical unresolved review-thread UI state is not itself a blocker when the current code has been independently verified and the reviewer explicitly distinguishes it as history.

If ChatGPT cannot access the repository, the browser is logged out, required evidence cannot be shared safely, or the same external blocker persists, report the exact blocker rather than fabricating approval.

### 9. Close out

- After explicit approval, preserve the approved ChatGPT tab as a deliverable and end browser control. Do not finalize the tab earlier.
- Reconfirm the remote PR head/base/state and a clean local worktree.
- If the user requested reusable memory, verify agentmemory health before saving, then save and read back the collaboration lesson.
- Give a self-contained final report with the PR link, exact head/base, key changes, truthful validation, explicit ChatGPT approval, known limitations, and deployment status.

## Guardrails

- Do not expose credentials or managed-account authentication material in prompts, logs, screenshots, API responses, or PR text.
- Do not let ChatGPT silently expand scope into deployment, merge, data deletion, policy changes, or unrelated refactors.
- Do not hide failed tests, interrupted suites, stale bases, or unpushed fixes.
- Do not ask for approval repeatedly without new evidence or a new head.
- Do not claim success from a promise to review, a partial answer, or a generic “looks good” that is paired with unresolved blockers.
- Do not finalize the browser while further review or fixes remain.
