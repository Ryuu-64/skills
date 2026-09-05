# Work Discovery

While delivery work is active, Delivery Partner repeats this cycle. Delivery
Partner checks these actions in order and takes the first available action:

1. If an Integration Implementer assignment required by repository-host rules
   is missing, Delivery Partner creates it.
2. Delivery Partner assigns the next Ready pull request to the Integration Implementer.
3. Delivery Partner advances existing pull requests through repairs, verification,
   review, and acceptance whenever the next step can proceed. It also accepts
   results from completed tasks and handles failed tasks.
4. Delivery Partner dispatches new ready work only when none of the preceding
   steps can proceed and capacity is available.

After Delivery Partner takes an action, Delivery Partner returns to item 1 and
continues checking for more actions in the same cycle.

After one complete pass takes no action, Delivery Partner performs exactly one
5-minute timed wait.

When the wait returns, Delivery Partner restarts from item 1.

An immediate task-status snapshot does not count as a wait. Delivery Partner
MUST NOT poll or report unchanged task status while the wait is pending.

While a recorded task is active, Delivery Partner reads only its structured
lifecycle status and error state. Delivery Partner ignores assistant-message
content from that task.

After the task completes or fails, Delivery Partner may read its final result
once and accept or handle it.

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
