Decision: use read-through cache only if p99 read latency exceeds 180 ms for 15 minutes.
Alternative: Keep direct reads.
Tradeoff: cache lowers read latency but can return stale data.
Unknown: cache invalidation cost remains unmeasured.
