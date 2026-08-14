# Performance Regressions

性能回归不要先靠日志，先测量。

1. 建立基线测量：计时 harness、`performance.now()`、profiler、查询计划
2. 再做二分或局部对比
3. 先拿到可靠数字，再尝试修复

原则：先测量，后修复。
