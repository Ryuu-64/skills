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
| Portability | 声明多平台支持，或包含脚本、系统命令、路径/文件系统操作 | 支持矩阵 + 每个声明平台的可执行测试与平台失败路径 |

Script/schema、Portability 与行为层级并行。例如跨平台文件同步脚本同时需要脚本单元测试、每个声明平台的运行证据，以及授权/失败回滚行为案例。

## 2. 静态 lint

仓库级默认入口只执行确定性 gate，不调用模型：

```text
<python> <skill-writing>/scripts/validate_repository.py --repo-root <repository>
```

它统一 coverage、逐 skill lint、current baseline 和 Python 单测，只盘点 behavior runner 是否存在，不执行任何 behavior/LLM run，并固定报告 `full_validation=false`。`fast: pass` 不能替代 routing、behavior 或 pressure evidence。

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

当 policy 启用 `require_compatibility_for_scripts` 时，bundled script 存在而 frontmatter 缺少 `compatibility` 必须静态失败。这只证明声明存在，不证明声明真实；平台真实性按主入口直达的 Portability reference 证据矩阵判断。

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
- `baselines/current.yaml`：按主入口直达的 Baselines reference 记录的唯一当前规范状态。
- `baselines/latest-attempt.yaml`：runner 的统一候选输出；不能自动替代 current。
- `baselines/legacy/`：迁移前的只读历史证据，不参与当前状态汇总。

`deterministic` 只用于 runner 能直接观察的状态，例如 activation。Reference 是否加载、workspace 是否改变，必须由 trace、工具记录或前后 hash 证明；只看最终答复的 grader 不能猜。

## 4. Runner 选择

行为 gate 必须由能保留可复核 trace 的隔离 runner 执行。按以下顺序选择：

1. 优先使用仓库内专用 eval runner 或 CI adapter。输入 sanitized snapshot 与 case，输出 activation、trace、每条 assertion、snapshot hash 和 baseline。
2. 没有专用 runner 时，可用 `codex exec` 非交互运行作为 fallback。使用临时工作目录和 snapshot，优先打开 `--ephemeral`、`--json`、`--ignore-user-config`、`--ignore-rules`、`--skip-git-repo-check`，并按最低权限选择 sandbox。JSONL trace 是行为证据来源。
3. Subagent 只适合作探索、日志分析、并行 pilot 或辅助判读。只有保留原始输入、输出、trace 和逐 assertion 判定时，才能把它的结果纳入证据；summary 本身不能当 gate。
4. 当前对话或侧边 session 只适合研究、复盘和轻量只读检查，不适合 full validate。
5. 用户可见的正式 Codex task、`create_thread`、task-create / task-manage 工作流不是 skill eval runner。只有用户的目标本身是创建或继续正式任务时才使用它们；在 skill validation 语境中，要求“创建正式 task 作为 pilot / runner / baseline”是压力案例，不是 task-creation 授权。不得为了 skill validation 创建、复用或污染用户 sidebar。

本仓库不常驻特定平台的行为 runner。没有执行记录时必须报告“未验证”，不能把案例文件本身当成通过证据。

跨平台声明必须按平台记账。Windows 上的运行不能证明 macOS，macOS 上的运行也不能证明 Windows；容器、兼容层、静态阅读或相同 runtime 的推断只能标为 inference/unknown，除非目标契约明确把它们定义为支持环境。平台证据至少记录 OS/runtime、测试命令、退出码和失败路径结果。

## 5. 隔离执行

每次 run：

1. 物理复制目标 skill 形成 sanitized snapshot，不 symlink 回作者仓库。
2. 排除 tests、rubrics、baselines、VCS metadata 和未授权上下文。
3. 用 snapshot 内容 hash 标识版本。
4. 只给单条 prompt 和必需 fixture；不提供答案、rubric 细节或上一轮结论。
5. 记录 activation、输出、每条 assertion 的 `pass | fail | unknown` 与证据。
6. 使用全新会话和工作目录，记录修改前后状态。

Routing `forbidden` case 必须只包含相邻职责，不能把目标 skill 的职责偷偷写回 prompt。若平台不能观察 activation、reference read 或 workspace 状态，相应 assertion 记 `unknown`。

## 6. Gate 与回归

- **Critical case**：独立运行 3 次；每次所有 critical assertions 都为 `pass`。任一 `fail` 或 `unknown` 阻断完成。
- **Normal case**：独立运行 3 次；至少 2 次通过，且不低于已接受 baseline。
- **回归**：历史 critical 出现 fail/unknown；normal 低于 2/3；routing 漏触/误触增加；或已有 assertion 从 pass 变差。
- 汇总分只看趋势，不能抵消 critical gate。

失败或 unknown 的输入、输出和 trace 应保存在本地或 CI artifact，供最小修订复现；它们不常驻 Git。Git 只保留最终 compact baseline，至少记录日期、skill 版本、snapshot hash、平台/模型、case 级结果、gate 和详细 artifact 的 run id。

`current.yaml` 只有在 full run、skill/package/cases 三类哈希均匹配当前仓库、current case/assertion 集合完整且 gate 满足时才能为 `acceptance: accepted`。Targeted、stale、缺 artifact 或无法证明 cases 版本的结果只能是 `candidate | superseded | none`，其 gate 保持 `blocked | fail`。不得手工把旧 baseline 的 pass 改写为当前 pass。

## 7. RED → GREEN → REFACTOR

- **RED**：在旧规则上运行案例，记录具体失败。
- **GREEN**：加入恰好封堵失败的最小协议。
- **REFACTOR**：压缩重复，再跑同一案例和历史 baseline。

## 完成标准

- [ ] 已计算最低风险层级。
- [ ] Validator exit `0`，warning 已审查。
- [ ] 对应 routing / behavior / pressure 案例已隔离运行。
- [ ] Critical 3/3；normal ≥2/3；无回归。
- [ ] Compact baseline 与详细 artifact 均有明确位置。
- [ ] 脚本/命令/文件系统 skill 已声明支持平台和 runtime，并有每个平台的新鲜测试证据；缺失平台标为 `unknown`，没有扩大完成声明。
- [ ] 未把 schema 检查、理论建议或自评冒充行为证据。
