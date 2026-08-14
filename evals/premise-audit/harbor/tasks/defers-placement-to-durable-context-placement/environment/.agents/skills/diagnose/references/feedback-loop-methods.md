# Feedback Loop Methods

按此顺序尝试构建循环：

1. 失败的测试
2. Curl / HTTP 脚本
3. CLI 调用
4. 无头浏览器脚本
5. 重放捕获的 trace
6. 一次性 harness
7. 属性 / fuzz 循环
8. 二分 harness
9. 差分循环
10. HITL 脚本（最后手段）

把循环当产品对待：

- 能更快吗？缓存 setup、跳过无关初始化、缩小测试范围
- 能更确定性吗？固定时间、seed RNG、隔离文件系统、冻结网络

一个 30 秒的 flaky 循环几乎等于没有循环；一个 2 秒的确定性循环是调试的超能力。
