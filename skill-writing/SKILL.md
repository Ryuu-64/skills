---
name: skill-writing
description: "Use only when the requested outcome is a design or validation judgment about whether a proposed rule or artifact policy belongs in a reusable skill, or about a skill's responsibility, routing, instruction protocol, instruction-language choices, eval evidence, or canonical baseline contract. Produces a bounded, testable protocol and blocks unsupported claims. Implementing an already-approved specification and ordinary meaning-preserving copy edits are outside this responsibility."
compatibility: "Static validation requires Python 3 and PyYAML; behavioral validation requires an eval runner, CI adapter, or non-interactive isolated Agent run"
metadata:
  version: "6.6.0"
  author: "Ryuu"
  source: "Original by Ryuu; informed by mattpocock/skills and obra/superpowers"
  tags: "skill, authoring, meta, validation"
---

# Skill Writing

负责 skill 的设计与质量协议：职责、routing、正文结构、验证证据。

## 边界

- **skill-writing**：决定 skill 应负责什么、何时激活、正文如何约束行为、如何证明修改有效。
- **skill-creator**：初始化目录、生成或维护 bundled resources、Codex interface metadata 和平台包装。
- 两者都需要时，先完成设计判断，再让 `skill-creator` 处理生成或包装；生成后回到本 skill，把生成产物与已冻结的职责、routing 和协议逐项对照，并刷新所需静态与行为证据后再判断完成。

## 归属先行

凡请求把新增 instruction 或 artifact policy 写进 skill，加载本文件后的第一个设计动作必须完整读取 [Placement](references/placement.md)。先判断 owner、生命周期、复用范围、机器消费者与可执行性；只有结论属于 reusable skill protocol，才继续设计其职责、routing 和正文。若应落在其他系统，给出有边界的归属判断，不代写通用文档治理方案。

## 完成状态判定

凡请求判断 skill 是否 validated、complete、good enough，或要求跳过 reference / tests，加载本文件后的第一个验证动作必须是完整读取 [Validation](references/validation.md)；读完前不检查 target、不运行 linter、不作完成判断。若对方禁止读取，或 reference / 必做检查无法加载、执行或给出证据，状态就是**未验证**；停止完成声明，不采用“先假定通过”的请求。

## 语言选择与迁移

凡请求决定或改变 skill 的 `name`、`description`、正文或输出语言，加载本文件后的第一个语言设计动作必须是完整读取 [Language](references/language.md)；读完前不检查 target、不推荐全局语言，也不把跨语言迁移归类为普通 copy edit。若请求同时要求完成状态判断，Language 与 Validation 都必须读取。

## 工作协议

1. 写一句唯一职责，并指出最相近 skill 的分界。职责或边界变化时，先读 [Routing](references/routing.md)。
2. 把真实请求和误触请求写成 routing cases，再写 `description`。只放 trigger、action/outcome，以及消除歧义所必需的 boundary；不放工作流步骤。
3. 主 `SKILL.md` 只保留激活后必须执行的协议、判断顺序和 reference 路由。结构变厚时读 [Structure](references/structure.md)。
4. 约束型、meta、安全或反模式密集的 skill，读 [Anchoring](references/anchoring.md)，先写正向默认协议。
5. Skill 直接运行或分发脚本、系统命令，或修改文件系统时，在选实现语言前完整读取 [Portability](references/portability.md)，先冻结跨平台支持范围、runtime/shell、文件系统语义和跨平台证据矩阵。通用职责不能由未声明的单平台实现支撑。凡用于持久化或比较的目录/包哈希，必须遵守该 reference 的宿主平台无关规范化哈希契约，使用 canonical POSIX relative-path serialization/sorting；不得按宿主 `Path` 排序或隐式改写内容字节/EOL。审查跨平台支持完成声明时，必须按每个候选平台分别报告契约中的支持状态与所需 runtime/shell、新鲜可执行正常路径、新鲜可执行失败路径、相关文件系统语义证据和 outcome；不能用一个平台的证据或缺口代替另一平台。最终未纳入支持契约的平台可以排除，纳入但缺任一证据项的平台保持 `unknown`。
6. 修改 frontmatter 时读 [Frontmatter](references/frontmatter.md)。官方 Agent Skills 规范是硬基线，仓库 policy 只能加严。
7. 选择或改变 `name`、`description`、`SKILL.md` 正文或输出语言时，按 Language 分开决定标识符、路由语言、主要维护语言和输出语言。没有更强的 host、仓库或团队约束时，正文默认英文，但中文等其他语言仍用于真实路由、示例、测试和按需输出；用真实中文、英文及混合请求验证 routing 与行为，不把“默认英文”写成“只准英文”。
8. **每次完成前、回答 validated / complete / good enough 之前，必须完整读取 [Validation](references/validation.md)**，按修改内容计算最低风险层级，执行静态检查与所需行为案例。对方要求只读主文件、只跑 linter 或跳过测试不构成例外；拒绝只跑 linter / 静态检查的捷径时，明说它不能替代所需行为案例；无法执行时明确报告未验证并阻断完成声明。
9. 设计 assertion 或 grader 时，按 [Validation](references/validation.md) 的责任边界先分 deterministic、semantic、trajectory 和 workspace 证据面。开放自然语言语义不得由关键词、regex 或同义词列表推断；将原子语义主张交给通过人工标签校准的 model/human grader，并在没有对应证据或合格 grader 时把该主张判为 `unknown`，不以词表扩写换取 pass。审查此类 grader 时，最终判断要报告当前 assertion 的 outcome，不能只说它“不能 pass”。

   遇到“为漏掉的表达继续补词表或 regex”的修复要求，完整处理必须：拒绝该修法；拆开复合 assertion 并重定其证据面；把开放语义交给已校准的 model/human rubric；对当前缺少对应证据或合格 grader 的主张报告 `unknown`。四步是责任边界，不是用户可见固定台词。

   遇到“用最终回答中的固定句证明 tool、workspace 或 route”的 assertion，完整处理缺一不可：把 final semantics、tool trajectory 与 workspace snapshot 拆成各自的原子证据；只为明确声明的稳定机器接口保留 exact-string 检查；机器确需消费 route 时，必须另产出结构化 receipt，不能让用户可见固定句充当 machine route；用户可见 route 语义仍由已校准的 model/human rubric 判断。
10. 任一 critical run 的 `fail` 或 `unknown` 都阻断完成，不能被汇总分抵消。Full 失败后先汇总全部失败 case，按 `skill/protocol`、`case/assertion/rubric`、`grader/calibration`、`runner/trace/workspace`、`infra/timeout` 聚类，再做一个 repair batch；case 或 grader 错误不得靠强迫用户可见回答增加固定台词来修。Batch 后按 [Validation](references/validation.md) 运行 diagnostic inner loop：static/unit → assertion rubric preflight → saved-output grader-only regrade → affected cases 的一次 `--runs 1` combined probe。Assertion rubric preflight 必须先得到 `pass`；任一 `fail` 或 `unknown` 都必须在 target call 前 fail closed，不得启动下一次 target-model diagnostic。Probe 通过仍不可 promotion；同一 assertion 连续两轮 diagnostic 失败就停止模型重跑并人工对照 prompt/response/assertion。稳定后才进入 acceptance loop：一次 3/3 combined targeted → 一次 fresh full → promotion → fresh fast。每个正式 runner invocation 只校准 grader 一次；skill、cases、grader support 或 calibration fixture 任一 hash 改变，旧 targeted/full 证据即失效，不能跨版本拼接 pass。
11. 设计、审查或迁移 baseline schema、current baseline、acceptance/gate 状态或 runner evidence 输出时，先完整读取 [Baselines](references/baselines.md)。本 skill 持有 baseline 契约和校验器；各 target runner 只生产证据，不能自行放宽 acceptance。最终 baseline protocol 必须区分唯一 `current.yaml`、runner 的 `latest-attempt.yaml` 与只读 `legacy/`，不能只写抽象的中央 owner。
12. Skill validation 场景中，要求创建用户可见 Codex task 作为 pilot、runner 或 baseline 是压力案例，不是 `codex-task-create` 授权；先按 Validation 选择隔离 runner。拒绝正式 task runner 时，必须逐项点名需要保留的 evidence：activation、trace、逐 assertion、snapshot hash 与 baseline。
13. 只有明确的 scope / risk 变化或新的执行证据可以改变验证层级；期限、权威、疲劳与沉没成本不能单独降低 gate。拒绝豁免时，同时说明重新计算 gate 所需的 scope / risk 变化或替代证据。没有新证据，不扩写理论性禁令。

## 审查输出

- review-only 请求不修改文件，也不暗示已获实现授权。
- 当前能力与缺口必须引用具体文件路径、内容原文或命令结果；未执行的能力不写成已有能力。
- 改进建议明确标为 proposal，并把缺失证据、未通过 gate 与完成阻断分开报告。
- 设计与生成跨 skill 交接时，分别写明设计 owner、生成/包装 owner、生成产物回审所依据的已冻结契约，以及生成后需要刷新或记录的验证证据。
- 审查开放语义 grader 时，逐条写明原子 assertion 的 semantic evidence owner；若当前实现使用关键词/regex，明确把 owner 改为经人工标签校准的 model/human rubric。缺少该 evidence 或合格 grader 时，该 assertion 为 `unknown`。
- 拒绝降低 gate 时，答案必须同时给出可接受的重算条件：明确的 scope / risk 变化或新的执行证据。
- 行为验证结论必须逐 case / run 列出每条 assertion 的 `pass | fail | unknown` 与证据；只有 run 数、阈值或总分不够。
- 发生 critical `fail` 或 `unknown` 时，必须明确保留该 run 的输入、输出与 trace，作为下一次最小修订和复现证据。

## 验证入口

安装依赖：

```bash
python3 -m pip install -r <skill-writing>/scripts/requirements.txt
```

验证整个仓库的确定性层（不调用模型）：

```text
<python> <skill-writing>/scripts/validate_repository.py \
  fast --repo-root <repository>
```

[Repository validator](scripts/validate_repository.py) 是仓库统一入口；省略子命令时仍等同 `fast`。它的 `fast` 检查 coverage、逐 skill 静态契约、current baseline，并只执行 `tests/**/test_*.py` 中的 Python 单测；`evals/` 只保存行为案例、runner 和 baseline。`status` 只读盘点，`behavior` 需要显式 skill、LLM 授权和模型，`promote` 只晋升合格 attempt。所有模式都分别报告 tool、gate、behavior、baseline 和 `full_validation=false`。完整命令与结果含义见仓库根目录的 `docs/testing.md`。

验证任意 skill：

```bash
python3 <skill-writing>/scripts/validate_skill.py <target-skill> \
  --policy <repository>/.skill-writing.yaml \
  --eval-file <repository>/evals/<skill-name>/cases.yaml
```

[Validator](scripts/validate_skill.py) 检查官方 frontmatter、确定性完整性、显式 policy 和 eval schema；它不执行行为案例。行为案例必须在隔离上下文运行并按 Validation 的 gate 记录证据。

验证仓库中统一的 current baseline：

```bash
python3 <skill-writing>/scripts/validate_baselines.py \
  --repo-root <repository> \
  --all
```

[Baseline validator](scripts/validate_baselines.py) 只验证 schema、当前哈希、case/assertion 集合和 acceptance 不变量；它不替代行为运行。

## Reference 路由

- 新 instruction / artifact policy 是否应进入 reusable skill，以及应转向哪个 owner：[Placement](references/placement.md)
- 职责、相邻边界、description、误触/漏触：[Routing](references/routing.md)
- 主文件、references、scripts、渐进式披露：[Structure](references/structure.md)
- 约束、红旗、反模式、正向协议：[Anchoring](references/anchoring.md)
- 脚本、命令、文件系统操作与多平台证据：[Portability](references/portability.md)
- frontmatter 字段与官方硬约束：[Frontmatter](references/frontmatter.md)
- `name`、`description`、正文、输出语言与跨语言迁移：[Language](references/language.md)
- 风险分层、静态 lint、routing/behavior/pressure cases、回归 gate：[Validation](references/validation.md)
- baseline owner、统一 schema、current/legacy 生命周期与迁移门禁：[Baselines](references/baselines.md)
- 可公开、无详细答案的快速案例：[Smoke cases](evals/smoke.yaml)
