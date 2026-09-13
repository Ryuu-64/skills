# Dispatch record

An ordinary lookup of an unrelated existing task does not create a record.

## Storage and writer

The coordinating task saves one UTF-8 JSON file at
`work/task-dispatches/<coordinatorThreadId>.json`, relative to its own working
directory, not the receiving task's worktree. Use the actual current task ID
from host-provided context or native task metadata for `coordinatorThreadId`.
If the ID or a writable working directory is unavailable, report that persistence
cannot be established before starting a new creation request.

Only that coordinator updates its file. On continuation, reuse the same file;
another coordinator may read an explicitly identified predecessor's record but
does not overwrite it. This is an on-disk operational record that survives
context compaction and app restarts while the directory exists. Maintaining it
does not request a database, background service, Git commit, or push.

## Contents and updates

The file contains `coordinatorThreadId`, `coordinatorHostId`, `coordinatorCwd`,
and a `dispatches` array. Each entry contains:

| Field | Saved value |
| --- | --- |
| `workItem` | The requested work item's reference, or its scoped description when there is no Issue |
| `role` | The assigned responsibility, such as Implementer or Researcher |
| `title` | The requested title, replaced with the native title when returned |
| `target` | The target passed to `create_thread`, including its project and environment |
| `creationState` | One of the states below |
| `receipt` | The returned creation receipt, including any `clientThreadId`, or the creation error |
| `threadId`, `hostId` | Formal routing fields returned by native task tools; `null` until obtained |

Save the entry before invocation, then update it as each tool returns. Preserve
older entries when an explicitly authorized new attempt is added. The calling
workflow may add its own result or ownership fields to the same entry.

## Creation state

| State | Meaning |
| --- | --- |
| `prepared` | The request is recorded and the creation tool has not been invoked |
| `pending` | The tool is being invoked, or creation was accepted but identity has not been verified |
| `confirmed` | A native read verified the formal task ID against the requested work and target |
| `unresolved` | The request may have created a task, but the current recovery attempt cannot confirm its identity |
| `not_created` | The tool explicitly established that no task was created |

Set `pending` immediately before invoking the creation tool so an interruption
does not leave a sent request looking unsubmitted. A `clientThreadId` is a
temporary receipt, never a valid argument to a tool requiring `threadId`.
`confirmed` describes successful dispatch, not completion of the assigned work.

A timeout, missing list entry, or failed read does not establish `not_created`.
Keep the receipt and use `unresolved` when recovery stops without confirmation.
Do not automatically repeat a creation request after an uncertain result;
recover it through [Manage](manage.md#resolve-the-requested-tasks).
