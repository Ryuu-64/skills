---
name: verification-before-completion
description: "Use before claiming work is complete, fixed, passing, committed, or PR-ready. Checks whether the completion claim is supported by fresh evidence and reports any gap. Prefer verify-changes when the requested outcome is selecting and running checks for a concrete candidate, the normal implementation workflow for implementation, and diagnose for unknown root-cause investigation."
compatibility: "Requires terminal access to run verification commands"
metadata:
  version: "1.0.2"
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

不要把本 skill 当作实现、测试设计或根因分析的主流程：
- 用户要求选择或执行与具体 candidate 相称的检查时，用 `verify-changes`；本 skill 只在要做完成状态声明时检查证据是否足够。
- 用户要求实现或设计测试覆盖时，先使用普通实现工作流；只有最后要声明修好、通过或完成时才回到本协议。
- 用户要求排查未知原因、偶发失败或性能退化时，先使用 `diagnose`；只有最后要声明根因已确认、修复已完成或检查已通过时才回到本协议。

常见断言和验证方式见 `references/assertion-matrix.md`。常见借口和红旗见 `references/rationalizations.md`。

## Related

- `references/assertion-matrix.md`
- `references/rationalizations.md`
- `references/verification-patterns.md`
