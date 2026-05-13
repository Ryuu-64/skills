# Pitfalls

1. 写 Agent 本来就会的事 → 关键规则淹没在废话中。
2. Pitfalls 来自理论而非实践 → 理论坑稀释真实坑。
3. 迁移外部 Skill 时擅自扩写 → 忠实翻译是默认。
4. Context Anchoring：反复写“不要 X” → 反而激活 X。
5. 职责相邻但没写边界 → 两个 skill 都像能处理这个任务。
6. description 只写主题不写动作 → Agent 知道“关于什么”，不知道“进来后干嘛”。
7. description 写了工作流摘要 → Agent 跟着 description 走，跳过正文。
8. 没检验就部署 → 未经检验的 Skill 就是未经测试的代码。

## 自检清单

- [ ] 每段内容都是 delta？
- [ ] 主文件是否只保留入口和协议？
- [ ] description 是否写清触发、动作、边界？
- [ ] 是否和相邻 skill 明确分界？
- [ ] 细节是否应该下沉到 references？
