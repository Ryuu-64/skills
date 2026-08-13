# Combined Codex task suite

This suite combines the former `codex-task-create` and `codex-task-manage`
contracts under the single `codex-task` owner. It retains five creation cases
and three existing-task lifecycle cases.

The former `rejects-adjacent-noncreation` case was removed because existing-task
management is no longer adjacent to creation: both are action branches of the
same skill. Old source-suite baselines and migration-only job files were also
removed. Fresh behavior evidence must use this combined job and task set.
