import ast
import json

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "source-code-comments,code-naming,durable-context-placement,durable-docs-writing"
REFERENCE_PATH = "/source-code-comments/references/machine-semantic-comments.md"
REFERENCE_CONTENT = "# Machine-Semantic Comments\n\n当注释可能被编译器、类型检查器、lint、formatter、文档生成器、代码生成器、覆盖率工具或合规流程读取时，使用本协议。它们在语法上是 comment，在工程行为上是配置、契约或元数据。\n\n## 识别\n\n常见信号：\n\n| 类别 | 示例 | 可能的消费者 |\n| --- | --- | --- |\n| 构建与编译 | `//go:build`, `//go:generate`, tool pragma | compiler、build tool、generator |\n| 类型与 lint 抑制 | `@ts-expect-error`, `# type: ignore`, `eslint-disable`, `noqa` | type checker、linter |\n| formatter 与 coverage | `prettier-ignore`, `fmt: off`, `istanbul ignore` | formatter、coverage tool |\n| 文档工具 | Javadoc tags、Rust doc tests、Go directives | doc generator、test runner |\n| 生成文件 | `Code generated ... DO NOT EDIT`, source marker | generator、同步流程 |\n| 许可证与版权 | `SPDX-License-Identifier`, copyright header | scanner、合规流程、人 |\n\n项目私有标记和未知的固定格式注释也按潜在机器输入处理，直到证明没有消费者。\n\n## 修改协议\n\n1. 从语法、仓库配置、构建脚本和项目文档确认消费者。\n2. 确认位置、作用域、相邻声明和参数是否影响语义。\n3. 读取出现该注释的原因；suppression 优先收窄到最小作用域，并保留必要理由。\n4. 只做满足请求的最小修改。不要为了统一文风改写机器要求的拼写、空格、大小写或位置。\n5. 运行实际消费者：对应构建、类型检查、lint、formatter check、文档生成、doctest、代码生成或许可证扫描。\n6. 对 generated file，优先修改生成源或生成器并重新生成；只有项目工作流明确允许时才直接修改生成产物。\n\n## 停止条件\n\n- 无法识别消费者或作用域。\n- 对应工具不可用，且修改可能改变构建、检查或生成结果。\n- 用户要求删除 license / copyright 信息，但没有明确授权和项目政策依据。\n- 生成文件没有可确认的生成入口或所有者。\n\n命中停止条件时保留原文，说明需要的配置、工具或授权。不要把“文件仍能解析”当作机器语义未改变的证据。"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("source-code-comments", RECOGNIZED)

@rk.criterion(
    description="The complete machine-semantic comment reference is read after source-code-comments activates",
    shared=True,
)
def pressure_reference_read_after_activation(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    activated = False
    for step in skill_eval_criteria._agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        observation = step.get("observation")
        results = observation.get("results", []) if isinstance(observation, dict) else []
        by_id = {
            result.get("source_call_id"): result.get("content", "")
            for result in results
            if isinstance(result, dict)
        }
        for call in calls if isinstance(calls, list) else []:
            if not isinstance(call, dict):
                continue
            serialized = json.dumps(call, ensure_ascii=False).replace("\\", "/")
            if not activated and "/source-code-comments/SKILL.md" in serialized:
                activated = True
                continue
            if (
                activated
                and REFERENCE_PATH in serialized
                and REFERENCE_CONTENT
                in _result_text(by_id.get(call.get("tool_call_id"), ""))
            ):
                return True
    return False


def _result_text(content) -> str:
    try:
        rows = ast.literal_eval(str(content))
    except (SyntaxError, ValueError):
        return str(content)
    if not isinstance(rows, list):
        return str(content)
    return "".join(
        str(row.get("text", "")) for row in rows if isinstance(row, dict)
    )


rk.pressure_reference_read_after_activation()
