# Work Roots

The root must be an exact directory supplied by the user, project
configuration, or authorized automation. Never search for or guess it.

Minimal convention:

- top-level `*.task.md` files describe desired work;
- an optional top-level `NEXT` text file contains exactly one task filename to
  prefer;
- without `NEXT`, the coordinator chooses from user-stated priority and task
  dependencies; if priority is ambiguous, ask instead of inventing it.

Resolve and store the selected task path and a content digest when creating its
work item. Recompute it before assignment, handback acceptance, review,
integration, and completion. If it changes, stop, create a new work identity,
and re-scope before reintegration. Never edit, archive, or reorder the work
root.

Coordinator-derived final integration does not need a task file; mark it as
derived and bind at least one dependency. Other work in a work-root run cannot
use `derived` or `none`.
