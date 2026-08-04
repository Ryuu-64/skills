# Work Roots

Load this reference only when the entry is a user-maintained work directory.

The root must be an exact directory supplied by the user, project
configuration, or authorized automation. Never search for or guess it.

The minimal convention is:

- top-level `*.task.md` files describe desired work;
- an optional top-level `NEXT` text file contains exactly one task filename to
  prefer;
- without `NEXT`, the coordinator chooses from user-stated priority and task
  dependencies; if priority is ambiguous, ask instead of inventing it;
- task files are desired-work input, not live Delivery state;
- worker handles, model assignments, candidates, reviews, and completion
  status belong only in the Delivery state directory.

Resolve and store the selected task path and a content digest when creating
its work item. Recompute it before assignment, handback acceptance, review,
integration, and completion. If it changes, stop and create a new work
identity and re-scope before reintegration; a clean replay onto a newer target
does not cure source-task or source-digest drift. Never edit, archive, or
reorder the work root merely to make state appear complete.

Coordinator-derived final integration does not need a task file; mark it as
derived and bind at least one dependency. Other work in a work-root run cannot
use `derived` or `none`.

The root can live anywhere the host can access. Do not encode a fixed
repository-relative or home-directory location in this skill.
