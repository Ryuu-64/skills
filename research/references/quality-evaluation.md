# Quality Evaluation

Use this reference when the user asks whether research is enough, when a high-impact investigation is closing, or when existing material may be too narrow, homogeneous, or difficult to verify.

## Name the Target

Classify the intended output:

- `orientation`: a basic explanation of what something is;
- `answer`: a bounded factual or technical answer;
- `public-writing`: a publishable article or argument;
- `decision`: a product, engineering, financial, organizational, or other consequential choice;
- `systematic-review-plan`: a reproducible evidence-review protocol rather than an ordinary research answer.

Evidence that is enough for a lower target must not be promoted to a higher one without further support.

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

## Sufficiency Verdicts

- `sufficient-for-orientation`
- `sufficient-for-answer`
- `sufficient-for-public-writing`
- `sufficient-for-decision`
- `sufficient-for-systematic-review-plan`
- `insufficient`

Say explicitly when research is enough for one target but not another.

## Stop Test

Research may stop when:

- material claims have reliable evidence chains or explicit unresolved status;
- important disagreement and counterevidence are represented;
- limits and non-inferences are written;
- new sources mostly repeat existing evidence;
- the current target does not require stronger evidence;
- the answer states what new evidence would change it.

Research must not be called sufficient when:

- sources are concentrated in one author, institution, vendor, or citation chain;
- a disputed topic lacks counterevidence or alternative explanations;
- strong conclusions rely on snippets, rankings, unattributed summaries, or promotional claims;
- claim-to-source mapping is absent;
- causal, quantitative, or comparative wording exceeds the inspected method and baseline.

## Output

Return, in order:

1. `Verdict`: enough for what, and not enough for what;
2. `Blocking gaps`: only gaps that affect the target;
3. `Next checks`: at most three highest-information actions, or state that searching can stop;
4. `Boundary`: what the available evidence cannot establish.
