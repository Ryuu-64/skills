# Create

Create the requested separate top-level Codex task or tasks that the user can open and continue directly. This skill owns the creation side effect, target selection, and returned entries; it does not redefine goals or turn every task bootstrap into a session handoff. Treat the user's explicit request as authorization and do not ask for redundant confirmation.

A task bootstrap package should contain the goal or requested outcome, scope and non-goals when relevant, completion and verification conditions, context boundaries, stop conditions, risk gates, and authoritative references. It may also be an explicit initial prompt that already provides equivalent information.

## Core Protocol

1. Prepare one scoped bootstrap package per requested task:
   - Consume a supplied goal contract or complete initial prompt directly.
   - When the user explicitly names `goal-framer`, apply it before creation and use its goal contract as the bootstrap package.
   - When new work is too ambiguous to scope safely, use `goal-framer`; do not silently replace goal framing with handoff.
   - Apply `handoff` in inline mode only when the user explicitly requests continuation of unfinished current-session work, or when the new task depends on ephemeral current-session state that authoritative artifacts cannot reconstruct.
   - Do not forward the raw transcript.
2. Confirm the current Codex surface exposes a task-creation tool such as `create_thread`. If it does not, return each reusable bootstrap prompt and state that no task was created.
3. Choose the narrowest valid target for each package:
   - Use a verified project target only when the work depends on that repository or its files; resolve it through the available project-discovery tool.
   - Use a projectless target for general research, writing, or other work without repository dependencies.
   - "Independent task" means a separate conversation; it does not request a
     worktree. Follow an explicit environment request, otherwise use the native
     task-creation tool's project rules.
4. Create exactly one task from each bootstrap package. Keep packages independent, preserve the user's configured model and reasoning defaults unless they explicitly request overrides, and do not retry a failed creation automatically because that can create duplicates.
5. Return every created task entry and identify any package that failed. Preserve every returned `threadId` for later task reads. A `clientThreadId` is only a temporary creation receipt; do not report the task's current status from it. Do not wait for, read, steer, or archive a new task unless the user also asks for that lifecycle action.

## Boundaries

- Continue an existing formal task through the parent skill's manage branch.
- Fork a task only when the user wants completed conversation history copied into a branch.
- Use `goal-framer` to define new work; pass its accepted contract directly into this skill.
- Use `handoff` only to carry unfinished session state, not merely because the destination is another task or session.
- Delegate work whose result should return to the current task through a subagent workflow.
- Use automation or a heartbeat for scheduled or later follow-up work.
- Never report a task as created unless the creation tool returned a task or thread identifier for that package.

## Completion Contract

Finish in exactly one state:

- **Created**: every requested formal task exists, received its bootstrap prompt, and every entry is returned.
- **Partially created**: at least one task exists and at least one failed; return successful entries and map each failure to its bootstrap package without claiming full completion.
- **Not created**: no task exists; return reusable bootstrap prompts with the missing capability or creation errors stated clearly.
