# Work Discovery

While delivery work is active, refresh the status of active assignments,
current candidates, and linked pull requests or Issues once every minute.
Do not read or analyze the contents of running tasks.

After each status refresh, take the next available action in this order:

1. Assign the next Ready pull request to the Implementer responsible for integration.
2. Accept results from completed tasks and handle failed tasks.
3. Dispatch new ready work.

Resolve the exact repository and repository host from the current project
environment. Use the available repository-host capability to discover existing
work items in that repository.

Use recorded priority, readiness, dependencies, ownership, and project rules to
select the first item ready to proceed.

Ask the user only when current work cannot continue and no discovered item is
ready to proceed without their decision.
