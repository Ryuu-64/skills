# Source Evaluation

Use this reference before treating external material as evidence. Evaluate both whether a source is trustworthy and whether it can support the specific claim.

## Fast Verification Loop

1. **Pause:** Do not accept an unfamiliar page, author, screenshot, search snippet, or generated summary at face value.
2. **Investigate provenance:** Identify the author, publisher, date, version, method, incentives, and relevant expertise.
3. **Find better coverage:** Look for a more direct or independent source when the current one is derivative, promotional, incomplete, or contested.
4. **Trace the claim:** Follow quotations, statistics, benchmarks, and citations to the original context and confirm that it supports the wording used.

Keep this reasoning internal unless the user requests an audit trail or the source dispute is itself material.

## Source Fitness

Prefer the source closest to the fact being claimed:

| Claim type | Strong starting evidence | Common limitation |
| --- | --- | --- |
| Specification or supported behavior | Standard, official documentation, source code, release note | Describes intended or documented behavior, not necessarily real-world reliability |
| Measured effect | Original study, public dataset, benchmark with method and raw results | May not generalize beyond its sample, setup, or baseline |
| Product capability | Official product or API documentation | Cannot independently prove superiority, adoption, or outcomes |
| Engineering practice | Direct engineering report, incident review, method description | One organization may not generalize to another |
| Adoption or market state | Transparent survey, registry, official statistics, reproducible dataset | Sampling, definitions, geography, and time window can distort comparisons |
| User experience | Direct reports from identifiable communities or practitioners | Subject to selection bias and context dependence |
| Failure boundary | Limitation note, negative result, incident, issue history, counterexample | A single failure does not establish universal failure |
| Current local behavior | Repository, configuration, tests, logs, runtime observation | Proves only the inspected revision and environment |

No source tier is universally strongest. Official documentation is authoritative for documented interfaces; it may be weak evidence for independent effectiveness. Community material may be appropriate for reported experience but not for an official guarantee.

## Independence and Citation Chains

- Treat multiple pages that repeat the same study, press release, benchmark, or vendor claim as one evidence chain.
- Record commercial interests, advocacy positions, and undisclosed methodology when they affect interpretation.
- Use discovery sources to locate evidence; do not silently promote snippets, aggregators, AI summaries, rankings, or unattributed lists into evidence.
- Prefer an older source with an explicit version and inspectable method over a newer source with unclear provenance, while clearly stating the date.

## Conflict Handling

When sources disagree:

1. Check whether they use different definitions, populations, versions, dates, baselines, or methods.
2. Prefer the evidence most directly matched to the bounded claim.
3. Report unresolved conflict instead of averaging incompatible results.
4. State which additional evidence would change the current judgment.
