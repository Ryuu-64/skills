# Claim Review

Use this mode to verify claims in an existing draft, benchmark, quotation, source pack, or proposed conclusion. It judges each claim under the current evidence; it does not by itself decide whether the whole research package is sufficient.

## Required Context

Establish:

1. the exact original wording;
2. its subject, version, date, units, population, baseline, and intended use;
3. the cited or discovered evidence location;
4. the strength of conclusion the user wants to draw.

If missing context materially changes the verdict, narrow the claim or mark it unverified.

## Protocol

1. Split compound sentences into independently verifiable atomic claims.
2. Separate factual, causal, comparative, predictive, experiential, and recommended statements.
3. Map each claim to evidence that directly supports it; background relevance is not enough.
4. Trace quotations, statistics, benchmark results, and citations to their original context.
5. Check independent evidence, counterexamples, method limits, and conflicting sources.
6. Assign a verdict and confidence, then state what evidence could change them.

## Verdicts

| Verdict | Use when |
| --- | --- |
| `accept` | Direct, fit-for-purpose evidence supports the bounded wording and no material conflict remains |
| `revise` | The direction has support, but the wording is too broad, strong, current, causal, or comparative |
| `reject` | The best available evidence conflicts with the claim or the cited source cannot support it |
| `unverified` | Evidence is missing, indirect, untraceable, incompatible, or materially conflicted |

`accept` applies only to the reviewed scope and time.

## Confidence

- `high`: direct, traceable, fit-for-purpose evidence with independent support and checked boundaries;
- `medium`: credible primary support with limited gaps in scope, method, or independence;
- `low`: sparse, indirect, homogeneous, stale, or unresolved evidence.

## Output

Return:

| Claim | Type and boundary | Evidence | Verdict | Confidence | Revision or unresolved risk |
| --- | --- | --- | --- | --- | --- |

Then summarize the claims that block the intended output and list at most three highest-information next checks.
