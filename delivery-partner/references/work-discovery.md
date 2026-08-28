# Work Discovery

While delivery work is active, Delivery Partner takes the first available
action in this order:

1. Delivery Partner assigns the next Ready pull request to the Implementer responsible for integration.
2. Delivery Partner accepts results from completed tasks and handles failed tasks.
3. Delivery Partner dispatches new ready work.

If there is no Ready pull request to assign, no completed or failed task to
handle, and no new ready work to dispatch, Delivery Partner waits for 60
seconds. Delivery Partner then checks these three actions again from item 1.

Delivery Partner MUST NOT read or analyze the contents of running tasks.

Delivery Partner resolves the exact repository and repository host from the
current project environment. Delivery Partner uses the available
repository-host capability to discover existing work items in that repository.

Delivery Partner lists the candidate work items returned by the repository host,
but Delivery Partner does not read every work item in detail. Delivery Partner
checks them in recorded priority order and stops when one is ready to start.
Delivery Partner scans the full list again only when repository state changes or
the list may be incomplete.

Delivery Partner uses recorded priority, readiness, dependencies, ownership,
and project rules to select the first item ready to proceed.

Delivery Partner asks the user only when current work cannot continue and no
discovered item is ready to proceed without their decision.
