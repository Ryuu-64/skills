# DDD Modeling

目标文档已经确定为术语或领域建模文档时，用 DDD 解决“术语和边界应该怎么表达”。落点由 `durable-context-placement` 决定。

## 目标

- 用统一术语表达领域概念
- 识别同名异义和边界冲突
- 把不同概念和责任切清楚

## 写法

```markdown
# {Project Name} Terminology

## Terms

**Term:** One-sentence definition. Define what it is, not what it does.

## Relationships

- **Term A** contains multiple **Term B**
- **Term C** triggers **Term D**

## Ambiguities

- **Term X:** In module A it meant XXX, in module B it meant YYY. Standardised to XXX.
```

## 规则

- 定义它是什么，不是它做什么
- 一句话定义，避免长段解释
- 同一个概念多个名字时，选一个主名字
- 出现歧义就记录冲突和统一方案
- 让术语之间的关系可见
- 只收项目特有的术语，不收通用编程概念

## 审讯问题

- 这个词在当前计划里到底指什么？
- 同一个词有没有被不同人拿来指不同东西？
- 这个行为或规则到底属于哪个概念？
- 哪些词应该被统一，哪些词其实代表不同概念？

## Related

- `../../durable-context-placement/references/OWNERSHIP-AND-PLACEMENT.md`
