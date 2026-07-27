# Runtime and Platform Compatibility

当 skill 直接运行或分发脚本、系统命令，或修改文件系统时，平台范围是设计输入，不是实现完成后的补充说明。

## 先冻结支持契约

实现前写清：

- 支持的操作系统与最低版本；没有证据的平台标为 `unknown`，不要默认包含。
- 每个平台需要的 runtime、shell、系统命令和安装前提。
- 所有平台共享的公共行为，以及确实需要 adapter 的平台差异。
- 路径、大小写、Unicode、空格、换行、权限、symlink/junction、原子替换和失败回滚中哪些会影响该 skill。

通用描述不自动等于跨平台支持，但也不能由隐含的单平台实现支撑。只有两条有效路径：

1. 收窄 `description` / `compatibility`，只承诺已实现和验证的平台。
2. 保留多平台范围，提供可移植核心或明确 adapter，并逐平台验证。

如果 bundled script 只是可选 helper，也必须说明不使用它时的公共路径；否则它仍属于运行依赖。

## 实现选择

优先选择所有目标平台已有的 runtime 和单一公共接口。平台 wrapper 应薄，只负责启动同一个核心，不复制业务规则。

文件系统变更默认使用：

1. dry-run 产生确定性计划；
2. 写入临时 sibling；
3. 校验临时产物；
4. 把旧目标移动到可恢复 archive；
5. 提升临时产物；
6. 失败时恢复旧目标并报告未完成。

不要用“先删除目标，再复制来源”实现更新。路径解析后拒绝源/目标相同、互相嵌套或 archive 落入 source 的危险拓扑。

## 证据矩阵

每个声明支持的平台都要记录：

| 平台 | runtime/shell | 正常路径 | 失败路径 | 文件系统语义 | 结果 |
| --- | --- | --- | --- | --- | --- |
| Windows | 实际版本 | command + exit | command + exit | path/case/junction/replace | pass/fail/unknown |
| macOS | 实际版本 | command + exit | command + exit | path/case/symlink/permission | pass/fail/unknown |

最低覆盖：

- dry-run 零写入；
- missing、mismatch、extra、preserved；
- 路径含空格和 Unicode；
- 平台路径分隔符与大小写碰撞；
- symlink/junction 或明确拒绝策略；
- 复制、校验、archive、promote 任一步失败后的恢复；
- 多 target 和 archive 冲突；
- source fingerprint 在 apply 前后不变。

同一套跨平台单元测试可以复用，但必须在每个声明平台实际执行。只有 cases YAML、另一个平台的结果、静态代码阅读或“该 runtime 理论上可移植”都不能替代目标平台运行证据。
