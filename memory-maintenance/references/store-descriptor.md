# Store Descriptor

A memory store must declare, or the user must provide:

- root or API scope;
- authoritative entry points and allowed write targets;
- source inputs in priority order;
- record schema or minimum fields;
- source-rule locations and provenance requirements;
- runtime-data exclusions;
- write and optional Git authorization.

Do not infer these from a directory name. Missing write targets means audit only. Missing runtime policy means do not inspect unknown databases, caches, logs, or platform state.

An adapter is only a reusable descriptor plus platform-specific discovery and safety rules. It must be selected explicitly.
