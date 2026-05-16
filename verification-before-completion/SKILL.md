---
name: verification-before-completion
description: "Use before claiming work is complete, fixed, passing, committed, or PR-ready. Prefer this when the main question is whether a status claim has fresh verification evidence."
compatibility: "Requires terminal access to run verification commands"
metadata:
  version: "1.0.0"
  source: "Adapted from obra/superpowers (MIT)"
  tags: "verification, quality, discipline, engineering"
---

# Verification Before Completion

核心原则：先证据，再断言。

## 铁律

```
完成断言必须建立在新鲜验证证据之上
```

如果你要说某件事通过了、修好了、完成了，就先运行对应的验证命令，再根据输出表述结果。

## 验证协议

```
在声称任何状态或表达满意之前：

1. IDENTIFY：什么命令能证明这个断言？
2. RUN：执行完整命令（新鲜、完整）
3. READ：读完整输出，检查 exit code，数失败数
4. VERIFY：输出确认了断言吗？
   - 如果 NO：用证据说明实际状态
   - 如果 YES：带证据做出断言
5. 只有这时：做出断言
```

## 何时应用

在以下情况之前，总是执行验证协议：
- 任何形式的成功/完成断言
- 任何满意表达
- 任何关于工作状态的正面陈述
- 提交、PR 创建、任务完成
- 进入下一个任务
- 委托 Agent

常见断言和验证方式见 `references/assertion-matrix.md`。常见借口和红旗见 `references/rationalizations.md`。

## Related

- `references/assertion-matrix.md`
- `references/rationalizations.md`
- `references/verification-patterns.md`
