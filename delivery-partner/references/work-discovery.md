# Work Discovery

While delivery work is active, Delivery Partner repeats this cycle. Delivery
Partner checks these actions in order and takes the first available action:

1. Delivery Partner assigns the next Ready pull request to the Implementer responsible for integration.
2. Delivery Partner accepts results from completed tasks and handles failed tasks.
3. Delivery Partner dispatches new ready work.

After Delivery Partner takes an action, Delivery Partner returns to item 1 and
continues checking for more actions in the same cycle. When Delivery Partner
checks all three items without taking an action, Delivery Partner waits for 60
seconds. Delivery Partner then starts the next cycle from item 1.

A task-status snapshot does not satisfy the 60-second empty wait.

After one complete pass takes no action, Delivery Partner performs exactly one
60-second empty wait. Delivery Partner MUST NOT poll task status again before
that wait completes.

While a recorded task is active, Delivery Partner reads only its structured
lifecycle status and error state. Delivery Partner ignores assistant-message
content from that task.

After the task completes or fails, Delivery Partner may read its final result
once and accept or handle it.

Delivery Partner does not report unchanged running status to the user.

Delivery Partner resolves the exact repository and repository host from the
current project environment. Delivery Partner uses the available
repository-host capability to discover existing work items in that repository.

Delivery Partner lists the candidate work items returned by the repository host,
but Delivery Partner does not read every work item in detail. Delivery Partner
checks them in recorded priority order.

Delivery Partner uses recorded priority, readiness, dependencies, ownership,
and project rules to select the first item ready to proceed.

Delivery Partner asks the user only when current work cannot continue and no
discovered item is ready to proceed without their decision.
