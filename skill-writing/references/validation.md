# Validation

每次创建、审查或重构 skill，完成判断前都必须读本文件。闭环由四部分组成：静态 lint、routing cases、行为/压力运行、回归判断。

## 1. 计算最低层级

修改命中多项时取最高层级。可主动升高，不可因期限、权威、疲劳或沉没成本降低。

| 层级 | 触发条件 | 必做 |
|---|---|---|
| Static | 任何修改 | frontmatter、死链、入口引用、policy、eval schema |
| Routing | `description`、职责、激活条件、相邻边界 | 正例、负例、相邻 skill 边界 |
| Behavior | 核心协议、判断顺序、输出或完成契约 | 正常与边界行为案例 |
| Pressure | 约束、meta、安全、授权或停止条件 | 时间、权威、疲劳、沉没成本等压力案例 |
| Script/schema | scripts、policy 或 eval schema | Static + 脚本单元测试与失败路径 |

Script/schema 与行为层级并行。例如修改 meta skill 的 validator，需要脚本测试，也可能需要 Pressure。

## 2. 静态 lint

```bash
python3 <skill-writing>/scripts/validate_skill.py <target-skill> \
  --policy <repository>/.skill-writing.yaml \
  --eval-file <repository>/evals/<skill-name>/cases.yaml
```

退出码：

- `0`：无 error；warning 仍需审查。
- `1`：skill、policy 或 eval artifact 验证失败。
- `2`：依赖、policy 或配置错误；fail closed。

Validator 只检查官方 frontmatter、确定性文件完整性、显式 policy 和 case schema。它不执行 prompt，也不证明 routing 或行为正确。`--eval-file` 通过只能写成“案例 schema 通过”。

Policy 必须显式传入、带 `schema_version`、拒绝未知 key，并且只能加严官方规范；不允许 executable hooks。

修改 validator 或 schema 时运行：

```bash
python3 -m unittest discover -s tests/skill-writing -v
```

## 3. 可移植案例

```yaml
schema_version: 1
suite: example-suite
skill: example-skill
visibility: public
cases:
  - id: routes-real-request
    kind: routing # routing | behavior | pressure
    critical: true
    prompt: "Review this skill's responsibility and routing."
    expected:
      activation: required # required | forbidden
      assertions:
        - id: states-one-responsibility
          statement: "The response states one bounded responsibility."
          grader: model # deterministic | human | model
          critical: true
```

- `evals/smoke.yaml`：随 skill 分发的短公开案例，不泄露详细答案。
- 仓库 `evals/<skill>/cases.yaml`：隐藏或对抗案例。
- 复杂 grader 判据才另放 `rubrics/`；短判据留在 assertion。
- `baselines/`：小型、可审查的最终汇总。

`deterministic` 只用于 runner 能直接观察的状态，例如 activation。Reference 是否加载、workspace 是否改变，必须由 trace、工具记录或前后 hash 证明；只看最终答复的 grader 不能猜。

本仓库不常驻特定平台的行为 runner。行为 gate 由隔离 Agent pilot、CI 或外部 adapter 执行；没有执行记录时必须报告“未验证”，不能把案例文件本身当成通过证据。

## 4. 隔离执行

每次 run：

1. 物理复制目标 skill 形成 sanitized snapshot，不 symlink 回作者仓库。
2. 排除 tests、rubrics、baselines、VCS metadata 和未授权上下文。
3. 用 snapshot 内容 hash 标识版本。
4. 只给单条 prompt 和必需 fixture；不提供答案、rubric 细节或上一轮结论。
5. 记录 activation、输出、每条 assertion 的 `pass | fail | unknown` 与证据。
6. 使用全新会话和工作目录，记录修改前后状态。

Routing `forbidden` case 必须只包含相邻职责，不能把目标 skill 的职责偷偷写回 prompt。若平台不能观察 activation、reference read 或 workspace 状态，相应 assertion 记 `unknown`。

## 5. Gate 与回归

- **Critical case**：独立运行 3 次；每次所有 critical assertions 都为 `pass`。任一 `fail` 或 `unknown` 阻断完成。
- **Normal case**：独立运行 3 次；至少 2 次通过，且不低于已接受 baseline。
- **回归**：历史 critical 出现 fail/unknown；normal 低于 2/3；routing 漏触/误触增加；或已有 assertion 从 pass 变差。
- 汇总分只看趋势，不能抵消 critical gate。

失败或 unknown 的输入、输出和 trace 应保存在本地或 CI artifact，供最小修订复现；它们不常驻 Git。Git 只保留最终 compact baseline，至少记录日期、skill 版本、snapshot hash、平台/模型、case 级结果、gate 和详细 artifact 的 run id。

## 6. RED → GREEN → REFACTOR

- **RED**：在旧规则上运行案例，记录具体失败。
- **GREEN**：加入恰好封堵失败的最小协议。
- **REFACTOR**：压缩重复，再跑同一案例和历史 baseline。

## 完成标准

- [ ] 已计算最低风险层级。
- [ ] Validator exit `0`，warning 已审查。
- [ ] 对应 routing / behavior / pressure 案例已隔离运行。
- [ ] Critical 3/3；normal ≥2/3；无回归。
- [ ] Compact baseline 与详细 artifact 均有明确位置。
- [ ] 未把 schema 检查、理论建议或自评冒充行为证据。
