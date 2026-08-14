# Language

Language selection is a skill-protocol design decision, not a binary choice between Chinese and English. Decide the identifier language, routing language, body maintenance language, and output language separately, then validate them with real requests.

## Decision order

1. Establish hard constraints from the target host, the Agent Skills specification, and repository policy.
2. Inventory real Chinese, English, and mixed-language requests instead of substituting imagined internationalization needs.
3. Identify the primary maintainers, publication scope, and existing language of the target artifact.
4. Choose one primary maintenance language for the body. Without stronger host, repository, or team constraints, default to English and use other languages for necessary routing coverage, examples, and output.
5. Define the final output language separately so the body language does not silently determine the response language.
6. Validate the choice with routing, behavior, and pressure cases. Ecosystem prevalence or static lint alone is insufficient.

## Layered rules

### `name`

- Follow the stable slug accepted by the target host. The current Agent Skills specification requires lowercase ASCII letters, digits, and hyphens.
- This is an identifier-compatibility rule. It does not require `description` or the body to be English.
- Do not translate commands, paths, APIs, schema keys, code symbols, or other machine-consumed literals.

### `description`

- `description` is the routing entry and should match the language and concepts users employ in real requests.
- State the primary scenario, action, and outcome first, then add only the boundary needed to remove ambiguity.
- Without stronger publication or team constraints, use coherent English as the default primary language and add a small number of high-value Chinese or other local-language trigger expressions. Do not duplicate every sentence bilingually.
- "Trigger words" are not magic exact-match keywords. They are representative expressions that help the model recognize intent. For example, `write a skill`, `skill language`, and `cross-language migration` may all indicate the same design judgment.

### `SKILL.md` body and references

- Choose one primary maintenance language. Avoid paragraph-by-paragraph bilingual duplication that creates two drifting specification sources.
- Without an explicit contrary constraint, default to English. It is a more stable shared maintenance baseline across hosts, languages, and public reuse.
- An internal skill for a Chinese-speaking team, knowledge base, or workflow may reasonably use a Chinese body when the repository or maintainers explicitly treat Chinese as authoritative.
- "Default to English" is a maintenance and interoperability tradeoff, not a claim that English prompts are inherently more accurate, and it does not forbid Chinese or other languages.
- Keep necessary secondary-language content only in real routing samples, domain terms, output examples, or behavior fixtures.

### Final output

- Follow the user's explicit language request. When none is given, follow the language of the current request or the target artifact's convention.
- An English body does not require an English final response, and a Chinese body does not require every artifact to be Chinese.
- Preserve proper nouns, citations, code, commands, paths, APIs, and retrieval terms in their original form unless the user explicitly asks for translation.
- For mixed-language requests, use the single primary language that is clearest for the target reader. Use bilingual output only when the user or artifact requires it.

## Cross-language migration

Moving an existing skill body from Chinese to English, or the reverse, is not an ordinary copy edit and cannot be declared equivalent after sentence-by-sentence translation.

1. Freeze the old source, host, model, fixture, runner, and environment, then run the old baseline.
2. Extract a language-independent behavior contract:
   - `R`: routing that should and should not activate;
   - `B`: required behavior under normal input;
   - `P`: constraints that must hold under time, authority, or skip-validation pressure;
   - `O`: output structure, language, and evidence format.
3. Mark each old rule `preserve | clarify | deprecate | proposal`. Only `preserve` and approved `clarify` rules may enter an equivalence migration.
4. Re-author the new body independently in idiomatic target-language prose from the behavior contract. Do not mechanically follow the old sentence order.
5. Build a `contract → old evidence → new instruction → assertion` mapping so every requirement remains observable and testable.
6. Run an old/new comparison under the same host, model, fixture, and runner. Compare routing, behavior, output language, tokens, and elapsed time.
7. Any critical assertion with `fail` or `unknown` blocks a claim that the equivalent migration is complete. Report new design changes separately instead of hiding them in translation.

## Validation matrix

Cover at least:

- Chinese, English, and mixed-language should-trigger requests;
- Chinese, English, and mixed-language should-not-trigger requests;
- routing consistency when the primary body language changes but responsibility does not;
- conflicts among user language, repository artifact language, and fixed technical literals;
- pressure to translate sentence by sentence, skip the baseline, or present English as universally more accurate;
- historical routing, behavior, pressure, and output baselines.

For every behavior run, retain the prompt, final output, activation, trace, per-assertion result, snapshot hash, and environment identity. Static success proves only file structure. Ecosystem observations support only interoperability tradeoffs. Neither replaces isolated behavior evidence.

## Default conclusion

- Without a stronger constraint, default `description` and the body to English. Host, repository, team, and target-artifact constraints may override this maintenance default.
- Defaulting to English does not mean using only English. Continue using Chinese and other languages in real routing expressions, domain terms, examples, fixtures, evals, and on-demand output.
- The ASCII slug in `name`, the body's primary maintenance language, and the final output language are three separate decisions.
- A Chinese body remains reasonable for a Chinese-speaking team or knowledge workflow that explicitly maintains Chinese as authoritative.
- Bilingual capability comes primarily from real routing samples, an explicit output protocol, and multilingual evals, not from duplicating two bodies.
