# Machine-Semantic Comments

当注释可能被编译器、类型检查器、lint、formatter、文档生成器、代码生成器、覆盖率工具或合规流程读取时，使用本协议。它们在语法上是 comment，在工程行为上是配置、契约或元数据。

## 识别

常见信号：

| 类别 | 示例 | 可能的消费者 |
| --- | --- | --- |
| 构建与编译 | `//go:build`, `//go:generate`, tool pragma | compiler、build tool、generator |
| 类型与 lint 抑制 | `@ts-expect-error`, `# type: ignore`, `eslint-disable`, `noqa` | type checker、linter |
| formatter 与 coverage | `prettier-ignore`, `fmt: off`, `istanbul ignore` | formatter、coverage tool |
| 文档工具 | Javadoc tags、Rust doc tests、Go directives | doc generator、test runner |
| 生成文件 | `Code generated ... DO NOT EDIT`, source marker | generator、同步流程 |
| 许可证与版权 | `SPDX-License-Identifier`, copyright header | scanner、合规流程、人 |

项目私有标记和未知的固定格式注释也按潜在机器输入处理，直到证明没有消费者。

## 修改协议

1. 从语法、仓库配置、构建脚本和项目文档确认消费者。
2. 确认位置、作用域、相邻声明和参数是否影响语义。
3. 读取出现该注释的原因；suppression 优先收窄到最小作用域，并保留必要理由。
4. 只做满足请求的最小修改。不要为了统一文风改写机器要求的拼写、空格、大小写或位置。
5. 运行实际消费者：对应构建、类型检查、lint、formatter check、文档生成、doctest、代码生成或许可证扫描。
6. 对 generated file，优先修改生成源或生成器并重新生成；只有项目工作流明确允许时才直接修改生成产物。

## 停止条件

- 无法识别消费者或作用域。
- 对应工具不可用，且修改可能改变构建、检查或生成结果。
- 用户要求删除 license / copyright 信息，但没有明确授权和项目政策依据。
- 生成文件没有可确认的生成入口或所有者。

命中停止条件时保留原文，说明需要的配置、工具或授权。不要把“文件仍能解析”当作机器语义未改变的证据。
