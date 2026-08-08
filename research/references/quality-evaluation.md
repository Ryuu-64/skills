# Quality Evaluation

Use this reference when the user asks whether research is enough for a stated use, when a high-impact question is closing, or when existing material may be too narrow, homogeneous, or difficult to verify.

## State the Intended Use

Write one concrete sentence describing what the findings must enable. Use the user's words or name the downstream handoff directly. Examples:

- answer whether a specific API supports a required behavior;
- let a buyer choose between two named products under stated constraints;
- let a planner begin implementation planning without reopening the core technical direction.

Do not maintain a fixed target taxonomy. Different uses can require different evidence even when their output format looks the same. Research judges whether the evidence supports the stated use; the downstream skill judges whether its own artifact is ready.

## Six Checks

Mark each `ok`, `partial`, or `missing`:

| Dimension | Question |
| --- | --- |
| Task fit | Does evidence strength match the use, consequence, and requested precision? |
| Search breadth | Are relevant terms, source roles, positions, time periods, and contexts represented? |
| Evidence depth | Were original context, methods, samples, metrics, versions, and limitations inspected? |
| Synthesis | Does the result explain relationships, conflicts, boundaries, and implications rather than list sources? |
| Traceability | Can each material claim be followed to inspectable evidence? |
| AI-specific risk | Were fabricated citations, search pollution, citation-chain duplication, collage synthesis, and over-analogy checked? |

## Sufficiency Verdict

- `sufficient for the stated use`: the evidence is adequate for the concrete use named above;
- `insufficient`: one or more remaining evidence gaps could change or block that use.

Name the stated use in the verdict. If the user names several uses, judge each separately without promoting them into permanent categories.

## Stop Test

Research may stop when:

- material claims have reliable evidence chains or explicit unresolved status;
- important disagreement and counterevidence are represented;
- limits and non-inferences are written;
- new sources mostly repeat existing evidence;
- the stated use does not require stronger evidence;
- the answer states what new evidence would change it.

Research must not be called sufficient when:

- sources are concentrated in one author, institution, vendor, or citation chain;
- a disputed topic lacks counterevidence or alternative explanations;
- strong conclusions rely on snippets, rankings, unattributed summaries, or promotional claims;
- claim-to-source mapping is absent;
- causal, quantitative, or comparative wording exceeds the inspected method and baseline.

## Output

Return, in order:

1. `Verdict`: sufficient or insufficient for the stated use, naming that use;
2. `Blocking gaps`: only gaps that affect the stated use;
3. `Next checks`: at most three highest-information actions, or state that searching can stop;
4. `Boundary`: what the available evidence cannot establish.
