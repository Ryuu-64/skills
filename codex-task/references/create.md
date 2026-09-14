# Create tasks

Create the separate user-visible tasks the user requested. Use the supplied
outcome, scope, verification conditions, and source references as the initial
prompt. Do not forward the raw conversation transcript.

## Prepare the target

- Use a project target when the task depends on that repository or its files;
  obtain its project ID through `list_projects`.
- Use a projectless target for work without a repository dependency.
- Follow an explicit environment choice; otherwise follow `create_thread`'s
  project rules. An independent conversation does not itself request a worktree.
- Preserve the configured model and reasoning defaults unless the user selected
  overrides.

## Create and confirm

1. Call `create_thread` once for each requested new task.
2. Use [task identity resolution](manage.md#resolve-the-requested-tasks) to
   confirm the returned task. This check identifies the task; it does not wait
   for the assigned work to finish.
3. Return each entry's available native handle. Use the host's created-task UI
   entry for a successful creation receipt, retaining its actual identifier type.
   Report mixed results per task rather than calling the whole batch complete.
