# Multilingual Design

Load this reference only when language choice or cross-language migration is a
material part of the skill design.

## Separate the layers

Decide these independently:

1. `name`: use the portable identifier syntax required by the host.
2. `description`: express real user intent in language the intended users use.
3. instruction body: choose one authoritative maintenance language.
4. output: follow the user's requested language or the target artifact's
   established convention.

An English body does not require an English response. An ASCII identifier does
not require every instruction to be English. Preserve commands, paths, API
names, schema keys, and code symbols unless translation is explicitly required.

## Maintenance default

For a public, cross-host skill without a stronger repository or team constraint,
English is a practical default maintenance language. This is an interoperability
tradeoff, not a claim that English instructions are inherently more accurate.
A Chinese-maintained internal workflow may reasonably use Chinese as its single
authoritative language.

Avoid paragraph-by-paragraph bilingual duplication. Keep secondary languages in
real routing examples, domain terms, output examples, and evaluation prompts.

## Migration

Treat a change of authoritative instruction language as a protocol migration:

1. Extract the language-independent routing, behavior, boundary, and output
   contract from the current skill.
2. Re-author the new text from that contract instead of translating sentence by
   sentence.
3. Mark deliberate behavior changes separately from equivalence claims.
4. Compare representative should-use, should-not-use, and output cases in the
   relevant languages.

Without comparative behavior evidence, report the migration as implemented but
not behaviorally verified.
