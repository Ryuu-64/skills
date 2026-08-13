# Regression Test Seams

When the correct seam exists:

1. Write the regression test and observe it fail.
2. Apply the repair.
3. Observe the regression test pass.

## Correct Seams

- The test exercises the bug as it actually occurs at the call site.
- The test crosses the same interface used by the caller.
- The test failure proves the reported problem, not merely that an internal function returns a different value.

## Incorrect Seams

- A single-caller test cannot cover a bug triggered jointly by multiple callers.
- A unit test cannot reproduce the real trigger chain.
- The test bypasses the public interface and locks down internal implementation details.

When no correct seam exists, do not manufacture confidence with a shallow test. Record the architecture limitation and hand it to the architecture-improvement workflow after the repair.
