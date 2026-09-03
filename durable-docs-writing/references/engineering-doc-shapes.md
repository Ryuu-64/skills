# Engineering Doc Shapes

Use this reference when stable internal facts in an already selected target need a document shape, split, or navigation decision before writing.

## Shape Is Not Placement

文档形态说明读者要完成什么任务，以及内容应如何组织；它不决定仓库、目录、负责团队、指定编辑位置或平台固定位置。沿用已经批准的目标和仓库约定。若拆分或移动会产生新的文件位置，而负责团队、唯一需要人工维护的版本或更新方向尚未确定，就停止写入；不要推荐惯例目录或 fallback path。

`AGENTS.md`、README/community files 或机器可读规范等平台识别文件应留在已经批准的位置。portal、catalog、generated site 或 memory pointer 可以作为自动生成或只读副本，但不能成为第二个需要人工编辑的版本。

## Shape First

Before adding substantial content, identify the reader task:

| Reader task | Document shape | Write pattern |
| --- | --- | --- |
| Understand accepted feature behavior | Feature doc | Stable rules, lifecycle, states, boundaries, examples only when they clarify behavior |
| Understand system/module design | Design or architecture doc | Summary, scope, non-scope, context, design, tradeoffs, consequences, open limits |
| Understand a hard-to-reverse decision | ADR | One decision, context, decision, consequences, status, supersession links |
| Perform an operational task | Runbook or how-to | Preconditions, steps grouped by phase, verification, rollback or stop conditions |
| Look up facts repeatedly | Reference | Scan-friendly headings, tables, field/API/config entries, source links |
| Align vocabulary | Glossary or terminology doc | Term, definition, relationships, ambiguity, non-meaning |
| Preserve transient plan context | Plan or review doc | Current decision state, alternatives, unresolved questions, next actions |

If the existing target cannot serve the reader task without becoming confusing, do not force the content into it. Report that the target shape is mismatched and suggest a split, move, or index update. If the user still requires the known target, add only a short pointer or scoped section and note the structural risk.

## Size And Split Signals

Split or propose a new page when:

- one page starts serving multiple primary reader tasks;
- a runbook or how-to grows beyond one task closure or mixes normal flow, rollback, and background explanation;
- a design doc contains multiple independent decisions that deserve separate ADRs;
- a reference page becomes hard to scan for a specific field, command, API, term, or state;
- a README starts carrying facts that belong in feature, architecture, decision, or reference docs.

Do not split when the content is small, stable, and the existing heading already serves the same reader task.

## Navigation

Longer documentation is acceptable only when readers can find the right entry point. Add or preserve navigation when:

- a new page is created;
- a page is split;
- 替换重复内容后，只留一个需要人工维护的版本；
- an operational, migration, security, data, release, or recovery doc is moved away from the README.

优先使用简短索引条目指向这个人工维护版本，不要把同一组事实复制到多个位置。

When a page is moved, split, or replaced, navigation is not complete until old entry points and known backlinks are updated and the old body is redirected, marked `superseded`/`archived`, or removed under the repository's lifecycle policy. Use `semantic-sync-and-lifecycle.md` for that closure.

## Writing Rules

- Start long internal docs with the conclusion, scope, and non-scope before details.
- Keep stable facts separate from decision history, rejected options, and current implementation chores.
- Put durable facts in prose or tables before optional diagrams.
- Use examples to clarify a rule, not to become the only statement of the rule.
- 依据材料不完整时保留不确定性；不要把计划笔记升级为已确认行为。
