# Orchestration Flow

主 `SKILL.md` 是入口调度器；本文件只在需要更明确执行顺序时读取。

```text
1. 从环境变量读取并校验 `LLM_WIKI_ROOT`
2. 读用户任务，识别任务类型
3. 读 index.md 和必要的 wiki/sources 页面
4. 只加载命中任务类型的 references
5. 如需写入，先做脱敏和落点检查
6. 更新 wiki/sources/index/log 中的本次相关文件
7. 只 stage 本次任务文件，按 Git 规则提交推送
```

不要把本流程理解成每次都要执行全部分支。fact-check、diagram、installation、conflict recovery 都是条件分支。

## Repository Surfaces

- `wiki/`：长期复用的知识页
- `sources/`：原始研究记录和证据层
- `index.md`：导航首页
- `log.md`：增量更新日志
- `inbox/`：待处理资料
- `skills/`：Agent 执行规则
