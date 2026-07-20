# SIFT Checklist

Use this reference when a research task needs explicit source evaluation or claim tracing.

## Risk Scan

| Risk | Typical signal | Research response |
| --- | --- | --- |
| Generated summary confidence | Smooth prose without source support | Split into claims before summarizing |
| SEO source pollution | Ranking pages, listicles, copied definitions | Find primary or institution-level sources |
| Citation breakage | Article cites another article instead of the original report | Trace to original source or mark unsupported |
| Benchmark ambiguity | Missing dataset, version, hardware, prompt, metric, or config | Preserve settings and avoid broad comparisons |
| Time drift | Old API behavior, prices, model names, laws, policies, schedules | Verify current official source and record date |
| Anecdote-to-fact drift | Reddit, forums, blogs, personal experience | Treat as evidence of experience, not general fact |

## Reliability Grades

| Grade | Source pattern | Use |
| --- | --- | --- |
| A | Primary source: official docs, original paper, dataset, filing, law, release notes, direct benchmark report | Can support factual claims if current and context matches |
| B | Reputable secondary source with transparent sourcing and named authors or institutions | Good cross-check; avoid making it the only basis for high-stakes claims |
| C | Explainer, blog, community note, vendor comparison, tutorial | Use for orientation; trace important claims elsewhere |
| D | SEO content, unsourced AI output, anonymous repost, social thread without corroboration | Do not use as factual support |

## Claim Types

- `Factual`: Verify existence, identity, date, version, or definition.
- `Quantitative`: Verify units, methodology, sample, date, and whether numbers are copied correctly.
- `Comparative`: Verify baseline, benchmark setup, time window, and selection bias.
- `Causal`: Require stronger evidence than correlation or anecdote.
- `Recommendation`: Separate value judgment from evidence.
- `Quote`: Check wording, speaker, source location, and surrounding context.

## Source Investigation Prompts

Ask these before accepting a source:

- Who created it, and what incentives or constraints shape it?
- Is it primary evidence, a summary, or a summary of another summary?
- What date, version, region, product tier, or benchmark setup does it apply to?
- What claim does it directly support, and what claim does it not support?
- What would a high-quality dissenting or corrective source look like?

## Cross-Check Set

For durable knowledge, prefer at least two independent source classes:

- Primary source or original artifact.
- Independent reputable secondary coverage.
- Original data, benchmark config, code, changelog, or archive.
- Dissenting, corrective, or limitation-focused source.

If only one source exists, lower confidence and state why additional coverage is unavailable.

## Write-Through Notes

When working in a knowledge base:

- Put raw source notes, excerpts within copyright limits, bibliographic metadata, and retrieval dates in `sources/`.
- Put synthesized, de-duplicated conclusions in `wiki/`.
- Link each wiki claim back to source notes.
- Include `confidence`, `last_verified`, and unresolved questions for time-sensitive claims.
