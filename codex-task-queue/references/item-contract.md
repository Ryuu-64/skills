# Queue Item Contract

Read this reference before parsing a queue, interpreting pinned order, or
building a selected goal.

## Queue Layout

The exact queue root contains only optional control metadata and top-level item
files relevant to selection:

```text
<queue-root>/
├── pinned-next.json       # optional strict ordered set
├── first-item.task.md
└── another-item.task.md
```

The selector ignores files without the `.task.md` suffix except
`pinned-next.json`. It does not recurse.

The filename before `.task.md` is the stable item ID. Use 1-80 lowercase ASCII
letters, digits, dots, underscores, or hyphens. Do not duplicate the ID in
frontmatter.

## Minimal Item

```markdown
---
readiness: ready
priority: high
depends_on: []
---

# Outcome

Describe the result to achieve, not an implementation recipe.

## Completion evidence

- Name evidence that can be independently checked.
```

Chinese headings `# 目标` or `# 想达到的结果` and `## 完成证据` are also
accepted.

The frontmatter is a deliberately restricted profile, not general YAML:

- required keys: `readiness`, `priority`, `depends_on`;
- no duplicate or unknown keys;
- `depends_on` is an inline JSON array of item IDs;
- UTF-8 only.

## Field Semantics

`readiness`:

- `inbox`: captured but not triaged;
- `needs_clarification`: user input is required;
- `ready`: authorized for deterministic selection when all other gates pass;
- `parked`: intentionally excluded.

`priority`:

- `high`, then `normal`, then `low`;
- priority only orders otherwise eligible items;
- it never overrides readiness, dependency, state, authorization, or budget.

`depends_on`:

- dependencies are satisfied only by exact completed item versions from the
  orchestrator checkpoint;
- a matching filename, old completion, active task, or user-visible chat is
  not completion evidence.

A `ready` item must have nonempty Outcome and Completion evidence sections.
Other readiness states may remain incomplete because they are not
dispatchable.

## Strict Pinned Order

`pinned-next.json` is an optional UTF-8 JSON array of unique exact item IDs:

```json
["security-fix", "release-docs"]
```

While any pinned item version remains unfinished, selection is limited to the
pinned set in the listed order. The selector may skip an earlier
nondispatchable pinned item for a later dispatchable pinned item, but it never
falls back to an unpinned item. When no unfinished pinned item is dispatchable,
the queue is `blocked`.

This makes “先做这几个” an explicit user decision instead of a model inference.

## Version and State Bridge

The selector hashes the exact item bytes and returns:

- `input_version: sha256:<digest>`;
- a deterministic `goal_id` derived from item ID and digest;
- a `scope_key` derived from the resolved exact queue root.

Store `queue_item_id` and `queue_input_version` in the orchestrator goal
contract. On the next activation:

- pass nonterminal exact versions as `--active-ref`;
- pass completed exact versions as `--completed-ref`;
- changed content is a new version, not silent continuation;
- a changed active version requires user reconciliation.

## Commands

Resolve identity before querying durable state:

```bash
python3 <skill>/scripts/task_queue.py identity \
  --queue-root "/exact/path"
```

Select after reconciliation:

```bash
python3 <skill>/scripts/task_queue.py select \
  --queue-root "/exact/path" \
  --active-ref "item-a=sha256:<digest>" \
  --completed-ref "item-b=sha256:<digest>"
```

Options may repeat. Omit them only when the corresponding set is known empty,
or in side-effect-free plan mode when the result explicitly says state is
unknown.
