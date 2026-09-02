---
name: run-in-app-chatgpt-review
description: "Use when the user asks Codex to finish a software change and obtain final review from the signed-in in-app ChatGPT. Repeat review and remediation until the current pull request head is approved or a stop condition is reached."
---

# Run In-app ChatGPT Review

Finish the requested change, obtain an independent ChatGPT review of its PR, verify the findings, and repeat until the current remote head is explicitly approved.

The user's explicit request for this Skill
authorizes that browser-review workflow.

## Workflow

1. Follow the repository instructions and task-relevant skills to implement and verify the requested change.
2. Commit and push the reviewable state. Immediately before each review request, record the PR URL and current remote head.
3. Read `browser:control-in-app-browser` and reuse the signed-in ChatGPT tab. Use the current conversation when it is relevant and already in Chat; otherwise start a new conversation with Chat selected.
   Set the reasoning effort to `xhigh` and verify the Chat mode and reasoning effort before the first review request. Recheck them only if the tab or model changes. Continue only when both are available.
4. Before sending, inspect only the review state and composer once. If the composer contains unsent text, stop without changing it. Otherwise continue. Record enough state to confirm afterward that the message was sent exactly once.
5. For the first review, use exactly:

   ```text
   请审查这个 PR：<PR URL>
   ```

6. Send the exact message immediately:
   - locate the composer by role/name and `[contenteditable="true"]`;
   - call `fill(exactMessage)` once with the complete message;
   - press Enter in the next browser execution without rereading or comparing the draft;
   - read the page once and confirm that the latest user-message index advanced and the composer is empty.
7. Wait for ChatGPT's completed answer. Treat a running response, promise to review, or interim plan as incomplete.
8. Verify every finding against the recorded head. Fix real defects, rerun affected checks, commit, and push the new head. Reject stale or unsupported findings with evidence.
9. After fixes, immediately send exactly:

   ```text
   已修复，请重新审查这个 PR：<PR URL>
   ```

10. Accept completion only when the finished response explicitly approves the review and contains no unresolved P0/P1/P2 issue. Recheck that the remote head still matches the head reviewed; otherwise repeat on the new head.

## Browser execution

- Use one browser execution for each read, `fill`, Enter, or sent-state check.
- Set locator operations with `timeoutMs: 25_000` and browser executions to 60 seconds.
- After a timeout, make one read-only state check. Then either continue from the observed state or stop; never repeat `fill` or Enter when the send state is unknown.
- Reconnect only when the browser explicitly reports disconnection. Do not refresh the ChatGPT tab to recover.

## Completion

- Preserve the approved ChatGPT tab.
- Reconfirm the remote PR head and local worktree state.
- Report the PR, approved head, verification performed, and any remaining limitation.

## Boundaries

- Keep credentials and unrelated private data out of ChatGPT.
- ChatGPT review does not authorize merge, deployment, data deletion, or unrelated changes.
- Do not change code solely to obtain an approval phrase.
