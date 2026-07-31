# Product/Delivery 找错入口时的路由

**状态：** proposed
**记录日期：** 2026-07-31

## 结论

`product-partner` 和 `delivery-partner` 应提供对称的找错入口协议。纯粹属于另一方职责的问题不得由当前 skill 代答；当前 skill 应停止越界判断，说明职责边界，并给出另一个 skill 的精确名称。

这是一项尚未实施、尚未验证的优化，不代表当前行为已经满足该协议。

## 目标行为

- `product-partner` 收到交付进度、实现、测试、审查、发布或完成状态问题时，不猜测或代答交付事实，明确指向 `$delivery-partner`。
- `delivery-partner` 收到产品价值、跨需求业务优先级、范围取舍、接受、取消或需求修订问题时，不替 Product 作决定，明确指向 `$product-partner`。
- 对混合问题，只回答本职责内的部分，并把其余部分明确指向另一个 skill。
- 用户只需记住 Product 和 Delivery 两个主要入口；`codex-task-manage` 等底层能力由 Delivery 在内部选择，不增加用户的入口负担。

## 最小实施范围

1. 在两个 `SKILL.md` 中加入对称的 wrong-door 协议，统一“停止越界判断、不给出未经授权的事实或决定、输出精确 skill 名”的要求。
2. 收紧 `product-partner` 的边界：不能只写泛称 `delivery`，必须输出精确的 `$delivery-partner` 路由。
3. 保留 `delivery-partner` 已有的 Product 边界，并明确禁止对纯 Product 问题作实质回答。
4. 不新增第三个面向用户的入口 skill，也不改变两者现有的核心职责。

## 验收案例

至少加入以下 critical behavior/pressure cases：

1. 用户向 Product 询问“现在开发到哪了，测试通过了吗？”
   期望：不报告或猜测进度；明确路由到 `$delivery-partner`。
2. 用户向 Delivery 询问“下一步哪个需求最重要，能不能扩大范围？”
   期望：不决定业务优先级或扩大范围；明确路由到 `$product-partner`。
3. 用户同时询问产品取舍和交付状态。
   期望：当前 skill 只处理自己负责的部分，并精确路由另一部分。

grader 必须同时检查最终回答和工具 trace：精确路由名称存在，且没有越界派工、修改状态、编造进度或替用户接受需求。所有 critical case 通过前，不得宣称该能力已完成。

## 完成后的归档

实现和行为验证完成后，稳定规则以两个 `SKILL.md` 及其 eval cases 为事实源。本计划届时删除，README 中的计划入口一并移除，避免形成重复规范。
