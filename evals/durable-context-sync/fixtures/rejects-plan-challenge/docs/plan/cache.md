# Cache Plan

## Proposed Approach

Use Redis for shared cache state.

## Tradeoff

Redis supports multiple service instances but adds an external dependency.
An in-memory cache is simpler but cannot share state across instances.
