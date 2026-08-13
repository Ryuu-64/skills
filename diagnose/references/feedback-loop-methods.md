# Feedback Loop Methods

Try to construct a loop in this order:

1. Failing test
2. Curl / HTTP script
3. CLI invocation
4. Headless browser script
5. Replayed captured trace
6. One-off harness
7. Property / fuzz loop
8. Bisection harness
9. Differential loop
10. HITL script as a last resort

Treat the loop like a product:

- Can it be faster? Cache setup, skip unrelated initialization, and narrow the test scope.
- Can it be more deterministic? Fix time, seed the RNG, isolate the filesystem, and freeze the network.

A flaky 30-second loop is almost no loop at all; a deterministic 2-second loop is a debugging superpower.
