# Work Discovery

While delivery work is active, the Delivery Partner takes the first available
action in this order:

1. Assign the next Ready pull request to the Implementer responsible for integration.
2. Accept results from completed tasks and handle failed tasks.
3. Dispatch new ready work.

If there is no Ready pull request to assign, no completed or failed task to
handle, and no new ready work to dispatch, wait for 60 seconds. Then check
these three actions again from item 1.

Do not read or analyze the contents of running tasks.

Resolve the exact repository and repository host from the current project
environment. Use the available repository-host capability to discover existing
work items in that repository.

List the candidate work items returned by the repository host, but do not read
every work item in detail. Check them in recorded priority order and stop when
one is ready to start. Scan the full list again only when repository state
changes or the list may be incomplete.

Use recorded priority, readiness, dependencies, ownership, and project rules to
select the first item ready to proceed.

Ask the user only when current work cannot continue and no discovered item is
ready to proceed without their decision.
