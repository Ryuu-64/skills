# CONTEXT.md 格式

```
# {Context 名称}

## 语言

**术语名：** 一句话定义。它是什么，不是它做什么。

**术语名：** 一句话定义。

## 关系

- **术语A** 包含多个 **术语B**
- **术语C** 触发 **术语D**

## 示例对话

> **Dev：** "当 **Customer** 发起一个 **Order** 时，我们是立刻生成 **Invoice** 吗？"
>
> **Domain expert：** "不——**Invoice** 只在 **Fulfillment** 确认后才生成。"

## 标记的歧义

- **术语X：** 在模块A中表示XXX，在模块B中表示YYY。已统一为XXX。
```

## 规则

- **要有立场。** 当同一个概念有多个词时，选最好的那个，把其他列为"避免使用的别名"。
- **明确标记冲突。** 如果某个术语被歧义使用，在"标记的歧义"中指出并给出明确的解决方案。
- **定义要紧凑。** 最多一句话。定义它是什么，不是它做什么。
- **展示关系。** 用粗体术语名，有明显基数关系时标注。
- **只包含本项目 context 特有的术语。** 通用编程概念（timeout、error type、utility pattern）不属于这里——即使项目大量使用它们。加术语前先问：这个概念是这个 context 独有的，还是通用编程概念？只有前者才属于这里。
- **自然聚类时用子标题分组。** 如果所有术语属于同一个内聚领域，平铺列表也可以。
- **写一段示例对话。** 一段 dev 和 domain expert 之间的对话，展示术语如何自然交互，并澄清相关概念之间的边界。

## 单 Context vs 多 Context

**单 Context（大多数仓库）：** 仓库根目录一个 `CONTEXT.md`。

**多 Context：** 仓库根目录的 `CONTEXT-MAP.md` 列出所有 context、它们的位置以及它们之间的关系：

```
# Context Map

## Contexts

- [Ordering](./src/ordering/CONTEXT.md)
- [Billing](./src/billing/CONTEXT.md)
- [Fulfillment](./src/fulfillment/CONTEXT.md)

## 关系

- **Ordering** 发出 `OrderPlaced` 事件
- **Fulfillment** 监听 `OrderPlaced`，发出 `ShipmentDispatched`
- **Billing** 监听两者，共享 `CustomerId` 和 `Money`
```

Skill 推断适用哪种结构：
- 如果 `CONTEXT-MAP.md` 存在，读取它来找到所有 context
- 如果只有根目录的 `CONTEXT.md`，单 context
- 如果两者都不存在，在第一个术语被敲定时延迟创建根目录的 `CONTEXT.md`

当存在多个 context 时，推断当前话题属于哪个。如果不确定，询问用户。
