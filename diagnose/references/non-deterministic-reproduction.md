# Non-Deterministic Reproduction

The goal is not a clean reproduction, but a higher reproduction rate.

- Loop the trigger 100 times.
- Parallelize.
- Add stress.
- Narrow timing windows.
- Inject sleeps.

A 50% flake is debuggable; a 1% flake is not. Keep increasing the reproduction rate until the loop is useful.

If a loop genuinely cannot be constructed, stop, say so explicitly, and ask the user for:

- Access to a reproducible environment
- Captured artifacts such as a HAR file, log dump, core dump, or timestamped screen recording
- Permission to add temporary production instrumentation

Do not enter Phase 2 without a loop you trust.
