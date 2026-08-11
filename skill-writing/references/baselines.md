# Canonical Baselines

已迁移 eval suite 的 runner 身份绑定到 Harbor job、task set 和 verifier；
尚未迁移的 suite 继续绑定 `skill-writing/scripts/run_skill_eval.py` 或
`evals/<skill>/runner.py`。改变 Harbor task/verifier、兼容 runner 或 cases 后，原有
baseline 会按合同变 stale，必须通过迁移或正式运行流程重建，不能手工改 hash
或晋升 acceptance。

Baseline 是精确 skill/package/eval 快照的一份可审查验收摘要，不是案例定义，也不是原始 trace。

Accepted baseline 是发布或明确验收产物，不是日常修改的默认测试目标。普通开发默认运行 `check`，
需要行为证据时显式选择 case 并运行一次；不得为了维持 accepted 状态而在每次修改后自动跑 full。

## Owner 与生产者

- `skill-writing` 持有 baseline schema、acceptance/gate 不变量、校验器和迁移协议。
- Harbor 为已迁移 suite 生产 trial、trajectory、verifier 和 reward artifact，
  `skill_eval.py` 只校验并转换这些官方结果；尚未迁移的共享或专用 runner 是兼容生产者。它们都不能改变
  schema 或放宽 gate。
- target skill 只定义自己的职责和行为；不能自行宣布旧证据仍然 current。

## 唯一当前记录

```text
evals/<skill>/baselines/
├── current.yaml
├── latest-attempt.yaml
└── legacy/
```

- `current.yaml` 是唯一 current 状态，可为 `accepted`、`candidate`、`superseded` 或 `none`。
- `latest-attempt.yaml` 是统一 evidence adapter 输出。Targeted 或失败运行不得覆盖 current acceptance。
- `legacy/` 保留迁移前的 YAML/Markdown 和 RED 证据；只读，不参与机器汇总。
- Git history 保留旧 current。不要维护两个可编辑的 current 副本。

## Canonical schema

必需顶层字段：

```yaml
schema_version: 1
baseline_kind: full
acceptance: accepted
generated_at: "2026-07-29T00:00:00Z"
skill:
  name: example-skill
  version: "1.0.0"
current:
  skill_sha256: "<64 hex>"
  package_sha256: "<64 hex>"
  cases_sha256: "<64 hex>"
  case_count: 3
evidence:
  skill_sha256: "<64 hex or null>"
  package_sha256: "<64 hex or null>"
  cases_sha256: "<64 hex or null>"
runner:
  name: codex-exec
  version: "1"
  command: "codex exec --ephemeral --json"
  platform: "darwin"
  runtime: "python-3.14.6"
  model: "resolved model or explicit unknown"
  grader_model: "separately configured grader model when used"
  runs_per_case: 1
  grader_calibration_sha256: "<64 hex when a calibrated model grader is used>"
artifacts:
  run_id: "stable-run-id"
  location: "evals/example-skill/artifacts/stable-run-id"
  retention: repository-ignored
results:
  cases:
    - id: routes-example
      kind: routing
      critical: true
      result: pass
      runs: {total: 1, pass: 1, fail: 0, unknown: 0}
      assertions:
        - id: activates-example
          critical: true
          pass: 3
          fail: 0
          unknown: 0
gate:
  status: pass
  blockers: []
limitations: []
legacy_source: null
```

字段和值必须由 `baseline_contract.py` 和 `validate_baselines.py` 校验；未知 key fail closed。历史格式由 `migrate_baselines.py` 只降级迁移，合格 attempt 只能由 `promote_baseline.py` 晋升。

## Acceptance 不变量

`acceptance: accepted` 必须同时满足：

1. `baseline_kind: full`；
2. `gate.status: pass` 且 blockers 为空；
3. evidence 的 skill、package、cases SHA-256 全部等于 current；
4. case 与 assertion ID 精确等于当前权威定义：已迁移 suite 的 Harbor task manifest，或尚未迁移 suite 的 `cases.yaml`；
5. 每个 case 独立运行一次，所有 critical assertion 都 pass；
6. normal case 的单次运行通过，且不低于 accepted baseline；
7. artifact 有稳定 run id；location 不使用绝对 `/tmp`、盘符或用户目录。
8. 使用 model grader 时分别记录 target/grader 配置；若协议要求 calibration，绑定其 fixture hash 和详细 artifact。

这次运行必须来自一个 frozen full-run snapshot，绑定同一 skill/package/cases hash、
target/grader 配置与调度 seed。baseline
保留 `runs_per_case`、runner command、artifact run id 和 location，足以定位验收摘要。更细
的 epoch 顺序、seed、单 run receipt、snapshot manifest、target/grader/calibration call
ledger 和 retry evidence 属于 artifact contract；不要仅因调度细节就扩大 `current.yaml`
schema。校验器需要该细节时读取或校验 artifact，而不是把它复制成第二份 current 状态。

缺一项就降为 `candidate | superseded | none`，gate 为 `blocked | fail`。`unknown` 不能被总分抵消。

`regression-checked` 不属于 canonical baseline 的 acceptance 形态。它的 targeted attempt、
case results 和 frozen artifact 只证明调用方显式列出的影响范围；不得由 `promote` 写入
`current.yaml`，也不能和历史 full evidence 拼成 accepted。current baseline 可以在 regression
receipt 中作为 provenance 被引用，但不改变它的 hash、acceptance 或 gate。

## Migration

1. 原文件先移入 `legacy/`，不改内容。
2. 迁移器读取 legacy evidence，并重新计算 current hash/case/assertion 集合。
3. 只有 legacy 记录、Git ancestry 与 current 内容共同证明没有漂移时，才能生成 accepted current。
4. 任何缺失 hash、缺 run、case 漂移或无法解析的 Markdown 都保留为 blocked；迁移不是重跑。
5. 新行为运行写 `latest-attempt.yaml`。通过校验后才可更新 `current.yaml`。

```bash
python3.14 skill-writing/scripts/migrate_baselines.py --repo-root . --all --move-legacy
python3.14 skill-writing/scripts/validate_baselines.py --repo-root . --all
python3.14 skill-writing/scripts/promote_baseline.py --repo-root . --skill <skill-name>
```

不要手工覆盖 stale failed baseline；修订 grader contract 后，用当前 runner/snapshot/cases 重新运行或重新判读保留 trace。
