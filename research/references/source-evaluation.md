# Source Evaluation

Evaluate both whether a source is trustworthy and whether it can support the specific claim.

## Source Verification

1. Before using a source to support a material claim, MUST assess its provenance and fitness for that claim.
2. Quotations, statistics, benchmark results, and citations MUST be traced to their original context. If they cannot be traced, MUST NOT present them as verified.
3. When a source is derivative, promotional, incomplete, or contested, SHOULD seek more direct or independent evidence.
4. Multiple pages that repeat the same study, press release, benchmark, or vendor claim MUST be treated as one evidence chain.

## Selecting Sources

SHOULD select sources according to what the research needs to establish:

| Information needed | Suitable starting sources | Limits to check |
| --- | --- | --- |
| Formal requirement or supported behavior | Standard, official documentation, source code, release note | Establishes a formal definition or implementation, not necessarily real-world reliability |
| Observed effect | Original study, public dataset, benchmark with a transparent method | Limited by the sample, environment, and baseline |
| Product or project status | Official website, product documentation, release record | Does not independently prove effectiveness or superiority |
| Engineering practice | Engineering report, incident review, method description | One organization's experience may not generalize |
| Adoption or market state | Official statistics, transparent survey, reproducible dataset | Sensitive to sampling, definitions, geography, and time window |
| User experience | Direct reports from practitioners or identifiable communities | Subject to selection bias and context dependence |
| Limit, failure, or compatibility | Standard, implementation, test, incident, counterevidence | A single case may not establish a general boundary |
| Current local behavior | Repository, configuration, tests, logs, runtime observation | Applies only to the inspected revision and environment |

## Independence and Citation Chains

- Discovery sources MAY be used to locate evidence, but snippets, aggregators, AI summaries, rankings, and unattributed lists MUST NOT be treated as independent evidence.
- Commercial interests, advocacy positions, and undisclosed methodology MUST be considered when they materially affect interpretation.
- An older source with an explicit version and inspectable method SHOULD be preferred over a newer source with unclear provenance when it better matches the claim. Its date MUST remain clear when recency affects interpretation.
- Source diversity MUST NOT be required by itself. A narrow authoritative source may be sufficient unless the claim requires independent evidence or counterevidence.

## Conflict Handling

When sources disagree:

1. For a material disagreement, MUST check whether the sources use different definitions, populations, versions, dates, baselines, or methods.
2. SHOULD prefer the evidence most directly matched to the bounded claim.
3. MUST NOT average or merge incompatible results.
