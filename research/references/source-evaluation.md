# Source Evaluation

Evaluate both whether a source is trustworthy and whether it can support the specific claim.

## Source Verification

1. Before using a source to support a material claim, MUST assess its provenance and fitness for that claim.
2. Quotations, statistics, benchmark results, and citations MUST be traced to their original context. If they cannot be traced, MUST NOT present them as verified.
3. When a source is derivative, promotional, incomplete, or contested, SHOULD seek more direct or independent evidence.
4. Multiple pages that repeat the same study, press release, benchmark, or vendor claim MUST be treated as one evidence chain.

## Source Fitness

SHOULD prefer the source closest to the fact being claimed:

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

- Discovery sources MAY be used to locate evidence, but snippets, aggregators, AI summaries, rankings, and unattributed lists MUST NOT be treated as independent evidence.
- Commercial interests, advocacy positions, and undisclosed methodology MUST be considered when they materially affect interpretation.
- An older source with an explicit version and inspectable method SHOULD be preferred over a newer source with unclear provenance when it better matches the claim. Its date MUST remain clear when recency affects interpretation.

## Conflict Handling

When sources disagree:

1. For a material disagreement, MUST check whether the sources use different definitions, populations, versions, dates, baselines, or methods.
2. SHOULD prefer the evidence most directly matched to the bounded claim.
3. MUST NOT average or merge incompatible results.
4. An unresolved conflict that affects the conclusion MUST be reported.
