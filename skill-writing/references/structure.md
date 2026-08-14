# Structure

## Keep in the main file

- frontmatter used for activation and compatibility discovery;
- direct task-condition-to-reference routes;
- the rule that matching references load cumulatively.

## Move to references

- responsibilities, adjacent boundaries, protocols, decision order, and completion gates;
- long tables, detailed frameworks, and platform differences;
- extensive examples, counterexamples, and rubrics;
- knowledge needed only on a specific branch;
- background that does not affect the default execution order.

Every reference must be directly reachable from the main `SKILL.md` and have an explicit loading condition. Do not make one reference serve as another directory layer.

## Resource responsibilities

```text
skill-name/
├── SKILL.md              # executable entry
├── references/           # details loaded on demand
├── scripts/              # deterministic, repeatable tools
├── evals/                # public smoke cases without detailed answers
├── assets/               # used in output, not loaded as guidance
└── agents/               # platform interface metadata maintained by the applicable generator
```

Hidden cases, rubrics, and baselines are repository test assets and do not belong in an installable skill snapshot.

## Separation signals

- The main file contains instructions beyond disclosure routing.
- After reading it, the next action is still unclear despite the amount of theory provided.
- Platform detail crowds out the core protocol.
- A reference exists but the main file provides no conditional route to it.
- The same rule appears in multiple files in different forms.

When a skill bundles scripts, runs system commands, or writes to the filesystem, the main file must route directly to Portability and `compatibility` must match the actual support boundary. Do not hide the platform contract only in script comments or platform-specific examples.

The official 500-line figure is a ceiling signal, not a target of 499 lines.
