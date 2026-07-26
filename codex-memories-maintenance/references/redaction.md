# Redaction

Use before writing durable memory.

## Remove Or Generalize

Generalize these details unless the user explicitly needs them preserved in a private local memory file:

- personal names, organizations, customers, and teams;
- internal domains, URLs, IP addresses, tokens, keys, and local credentials;
- exact private paths that identify the user or organization;
- full logs, payloads, transcripts, and stack traces;
- precise numbers when a rough magnitude is enough.

## Keep

Usually keep:

- public tool names;
- repository-relative paths when they are needed for reuse;
- stable workflow names and skill names;
- source file names inside the memories folder;
- short evidence pointers.

## Final Check

Before writing, ask whether the memory would still be safe and useful if recalled in a future unrelated session. If not, store only an index pointer or ask the user for a narrower durable form.
