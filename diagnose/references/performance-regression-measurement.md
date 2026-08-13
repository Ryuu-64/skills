# Performance Regression Measurement

For a performance regression, measure before reaching for logs.

1. Establish a baseline measurement: timing harness, `performance.now()`, profiler, or query plan.
2. Then bisect or compare locally.
3. Obtain reliable numbers before attempting a repair.

Principle: measure first, repair second.
