---
name: verification-before-completion
description: "Use when about to claim work is complete, fixed, or passing, before committing or creating PRs. Requires running verification commands and confirming output before making any success claims — evidence before assertions always."
compatibility: "Requires terminal access to run verification commands"
metadata:
  version: "1.0.0"
  source: "Adapted from obra/superpowers (MIT)"
  tags: "verification, quality, discipline, engineering"
---

# Verification Before Completion

## 概述

Claiming work is complete without verification is dishonesty, not efficiency.

**核心原则：先证据，再断言。**

**违反这条规则的字面，就是违反这条规则的精神。**

## 铁律

```
没有新鲜验证证据 = 不得声称完成
```

如果你在这个消息中没有运行验证命令，你就不能说它通过了。

## 门控函数

```
在声称任何状态或表达满意之前：

1. IDENTIFY：什么命令能证明这个断言？
2. RUN：执行完整命令（新鲜、完整）
3. READ：读完整输出，检查 exit code，数失败数
4. VERIFY：输出确认了断言吗？
   - 如果 NO：用证据说明实际状态
   - 如果 YES：带证据做出断言
5. 只有这时：做出断言

跳过任何一步 = 撒谎，不是验证
```

## 常见失败

| 断言 | 需要 | 不够 |
|-------|----------|----------------|
| 测试通过 | 测试命令输出：0 failures | 上一次跑的，"应该能过" |
| Linter 干净 | Linter 输出：0 errors | 部分检查，推测 |
| 构建成功 | 构建命令：exit 0 | Linter 过了，日志看起来 OK |
| Bug 修了 | 测试原始症状：通过 | 代码改了，假设修了 |
| 回归测试有效 | 红-绿循环验证 | 测试过一次 |
| Agent 完成了 | VCS diff 有变更 | Agent 报告"成功了" |
| 需求满足 | 逐行对照 checklist | 测试通过了 |

## 红旗——停下来

- 使用"应该"、"大概"、"似乎"
- 验证之前就表达满意（"Great!"、"Perfect!"、"搞定了！"）
- 未验证就要 commit/push/PR
- 信任 Agent 的成功报告
- 依赖部分验证
- 想着"就这一次"
- 累了想收工
- **任何暗示成功但没有运行过验证的措辞**

## 合理化借口预防

| 借口 | 事实 |
|--------|---------|
| "应该能用了" | 跑验证 |
| "我很有信心" | 信心 ≠ 证据 |
| "就这一次" | 没有例外 |
| "Linter 过了" | Linter ≠ 编译器 |
| "Agent 说成功了" | 独立验证 |
| "我累了" | 疲劳 ≠ 借口 |
| "部分检查够了" | 部分检查证明不了任何事 |
| "换个说法，规则不适用" | 精神高于字面 |

## 关键模式

**测试：**
```
✅ [运行测试命令] [看到：34/34 pass] "全部测试通过"
❌ "应该能过" / "看起来对的"
```

**回归测试（TDD 红-绿）：**
```
✅ 写 → 跑（pass）→ 回退修复 → 跑（必须 FAIL）→ 恢复 → 跑（pass）
❌ "我写了回归测试"（没有红-绿验证）
```

**构建：**
```
✅ [运行构建] [看到：exit 0] "构建通过"
❌ "Linter 过了"（linter 不检查编译）
```

**需求：**
```
✅ 重读计划 → 创建 checklist → 逐项验证 → 报告差距或完成
❌ "测试过了，阶段完成"
```

**Agent 委托：**
```
✅ Agent 报告成功 → 检查 VCS diff → 验证变更 → 报告实际状态
❌ 信任 Agent 的报告
```

## 为什么重要

来自 24 个失败记忆：
- 用户说"我不信你"——信任破裂
- 未定义的函数 ship 了——会 crash
- 缺失需求 ship 了——不完整的功能
- 时间浪费在虚假完成 → 转向 → 返工上

## 何时应用

**在以下情况之前，总是：**
- 任何形式的成功/完成断言
- 任何满意表达
- 任何关于工作状态的正面陈述
- 提交、PR 创建、任务完成
- 进入下一个任务
- 委托 Agent

**规则适用于：**
- 精确措辞
- 同义改写
- 暗示成功
- 任何暗示完成/正确的沟通

## 底线

**验证没有捷径。**

跑命令。读输出。然后再断言结果。

这事不容商量。
