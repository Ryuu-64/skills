# Structure

主 `SKILL.md` 是可执行入口，不是背景手册。

## 主文件保留

- 激活后的唯一职责和相邻边界；
- 必须执行的核心协议与判断顺序；
- 何时加载哪个 reference；
- 完成 gate 和验证入口。

## 下沉到 references

- 长表格、详细框架、平台差异；
- 大量例子、反例、rubric；
- 只在特定分支需要的知识；
- 不影响默认执行顺序的背景。

每个 reference 必须从主 `SKILL.md` 直接可达，并写清加载条件。不要让 reference 再充当另一层目录。

## 资源职责

```text
skill-name/
├── SKILL.md              # 可执行入口
├── references/           # 按需加载的细节
├── scripts/              # 确定性、可重复执行的工具
├── evals/                # 可公开且不泄露详细答案的 smoke cases
├── assets/               # 输出使用，不加载为指导
└── agents/               # 平台 interface metadata（由对应生成 skill 维护）
```

隐藏案例、rubric 和 baseline 属于仓库测试资产，不放进可安装 skill 快照。

## 拆分信号

- 主文件超过约 100 行且大部分不是默认协议；
- 读完知道很多理念，却不知道下一步；
- 平台细节挤压核心协议；
- reference 存在但主文件没有条件入口；
- 同一规则在多个文件出现不同版本。

存在 bundled script、系统命令或文件系统写入时，主文件必须直接路由到 Portability reference，并让 `compatibility` 与实际支持范围一致；不要把平台契约只藏在脚本注释或某个平台的示例中。

官方 500 行是上限提示，不是把主文件写到 499 行的目标。
