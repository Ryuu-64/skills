# Coverage Planning

Load this reference for Question Research involving comparisons, best-practice questions, ecosystem or adoption research, recommendations, uncertain terminology, or any conclusion that depends on multiple kinds of evidence.

Do not load it mechanically for narrow Topic Research, a single version or field lookup, a closed source pack, or a purely local diagnosis.

## 1. Write a Research Contract

Before broad search, define:

- the stated use to support;
- time, geography, technical stack, population, and user constraints;
- explicit non-goals and prohibited extrapolations;
- the decisions or conclusions that evidence could change.

Keep the contract proportional. A short comparison may need four lines; a high-impact decision may need a detailed scope.

## 2. Build a Claim Map

List only decision-relevant atomic claims. Consider:

- definition and recognized terminology;
- mechanism or causal explanation;
- measured effect and known limitations;
- real-world engineering or organizational practice;
- product, platform, or open-source implementation;
- interoperability and migration;
- failure modes, counterexamples, costs, and applicability boundaries.

Do not draft the finished narrative first and retrofit sources afterward.

## 3. Select Source Roles

Mark each plausible role `required`, `N/A`, or `unknown`, with a reason:

| Source role | What it can establish |
| --- | --- |
| Standards and specifications | Formal definition, protocol, compliance, or minimum requirement |
| Primary empirical evidence | An effect observed under a stated method, sample, and baseline |
| Large-scale practice | How an organization operated under real constraints |
| Product or platform implementation | A provider's documented interface or behavior |
| Open-source implementation | Inspectable mechanisms, design choices, releases, and issue history |
| Interoperability | Exchange formats, integration behavior, and compatibility |
| Failure and counterevidence | Limits, negative results, incidents, criticism, and tradeoffs |
| Current local evidence | Applicability to the user's revision, configuration, tests, or runtime |

This is a gap detector, not a quota. A role is required only when missing it could change a material conclusion.

## 4. Fan Out Query Families

Consider:

- terminology: formal names, synonyms, former names, and adjacent concepts;
- claim: direct support or contradiction for an atomic claim;
- source role: standards, papers, source code, official data, implementation reports, or incidents;
- counterevidence: limitations, failures, criticism, no-effect results, switching costs, and abandoned approaches.

Treat user-coined wording as a query seed until reliable sources show stable use.

## 5. Search Broadly, Then Read Deeply

Run a breadth pass first:

- find a candidate entry for every required role or record that none was found;
- identify source families, citation chains, incentives, and obvious duplicates;
- locate disagreements and missing definitions.

Then deep-read the sources most capable of supporting or changing the key claims. Do not stop because the first search path produced a coherent story.

## 6. Maintain a Claim Ledger

For each material claim, record:

- status: `supported`, `disputed`, `unverified`, or `out-of-scope`;
- supporting and conflicting evidence;
- source role and evidence-chain independence;
- time, scope, method, and applicability limits;
- what evidence would change the status.

“Someone implemented it” does not prove effectiveness. “The vendor documents it” does not prove independent superiority. “Several pages say it” does not prove independent confirmation.

## 7. Review Gaps

Before writing the conclusion, ask:

- Is a required role still empty?
- Is there only specification evidence, with no implementation or observation where one is needed?
- Is the case supported only by a vendor or advocate?
- Are there success stories but no failure boundary?
- Are comparisons using compatible definitions, dates, samples, and baselines?
- Did an uncertain phrase become an asserted formal term without evidence?

Continue when a gap could change the result. Otherwise state it as a limitation.

## Stop Conditions

Stop expanding the search when:

- every material claim has an explicit status;
- required roles are covered or their absence is disclosed;
- new sources mostly repeat existing evidence chains;
- conflicts, incentives, freshness, and applicability limits are represented;
- the answer states what new evidence could change the conclusion.

Budget exhaustion is a valid stop only when the conclusion is narrowed and the highest-information next checks are named.
