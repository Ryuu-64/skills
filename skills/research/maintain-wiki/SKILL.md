---
name: maintain-wiki
description: "Use when asked to search, research, distill, or lint content in the llm-wiki shared knowledge base. Maintains a multi-agent shared markdown knowledge base with mandatory desensitization before every write."
compatibility: "Requires llm-wiki repository cloned locally, git, and network access for web research"
metadata:
  version: "1.0.0"
  tags: [wiki, knowledge-base, research, git, safety]
---

# Maintain Wiki

## 核心约束

**写入顺序不可变：PULL → WRITE → COMMIT → PUSH。** 跳过 pull 会被远端拒绝。

**脱敏——最高安全红线。** 任何写入前，逐条检查 7 类敏感信息。推上去就删不掉了。

远端名约定：`origin`（cnb.cool）、`github`（GitHub）。两个都要推。

## Wiki 结构

```
wiki/           # 知识页，按主题分子目录
sources/        # 来源归档，只追加不改写
index.md        # 导航首页
log.md          # 操作日志，append-only
```

### Frontmatter 约定

`wiki/` 页：`title` `tags` `status` `created` `updated`
`sources/` 页：`title` `source_type` `source_url` `status` `created` `reviewed` `tags`

新建页必须带 frontmatter。旧页编辑时补齐。

### Commit 类型

| 类型 | 场景 |
|------|------|
| `docs:` | 新增/更新 wiki、source |
| `fix:` | 修正错误、补断链 |
| `refactor:` | 重组目录、重命名 |

## 操作原则

**有 URL 先读 URL。** 用户给的 URL 定义了研究方向。只看关键词搜成别的东西是最高频翻车点。

**先检查再写。** 读 `index.md` 和相关 `wiki/` 页，判断是新建还是增量更新。增量时保留原有内容，不覆盖。

**写入清单：** wiki 页 → source 页（含来源名 + URL）→ 更新 index.md → 追加 log.md → 脱敏检查 → commit + push。

**冲突处理：** 新发现与已有结论矛盾时，标注冲突（"来源 A 说 X，来源 B 说 Y，倾向 A 因为..."），保留双方证据，不静默覆盖。

**研究标准：** 3+ 独立来源，至少 1 个官方/权威。标注 [F]act（3+ 来源确认）/ [E]xperience（社区共识）/ [S]peculation（推断）。

**Push 被拒：** 多 Agent 并行写入的正常事件。fetch → pull --rebase → 检查合并质量 → 重推。不放弃。

**质量检查：** 扫描断链（wikilink 目标不存在）、孤儿页（无入链）、过时页（>90 天未更新）。只报告，等用户决策。

**恢复删除：** 通过 git 历史找回。3+ 入链必须恢复，1-2 入链询问用户，0 入链不动。

## 安全：脱敏

任何写入前逐条检查以下 7 类：

| # | 类别 | 敏感 → 脱敏后 |
|---|------|--------------|
| 1 | 公司/产品名 | "某互联网公司" |
| 2 | 内部项目代号 | "某微服务项目" |
| 3 | 含业务逻辑的代码片段 | 保留技术模式，去业务细节 |
| 4 | 客户/合作方 | "某金融客户" |
| 5 | 内部 IP/域名/URL | "内网服务器"（公开 URL ✅ 保留） |
| 6 | 精确数字（QPS、收入等） | "百万级 QPS" |
| 7 | 人名/组织架构 | "技术团队" |

✅ 保留：开源工具名、设计模式、RFC/GraphQL、学术论文、公开定价。

不确定是否敏感 → 不写入，询问用户。全部通过 → 才能 commit。

## Pitfalls

1. **只看关键词不看 URL** → 用户给了 `https://openai.com/index/harness-engineering/`，Agent 搜成 Harness 公司 CI/CD 平台。整轮作废。有 URL 先读 URL。
2. **跳过脱敏直接 commit** → 安全红线。推上去删不掉。
3. **source 页只有名称没有 URL** → 写"OpenAI 官方博客"没贴链接——后续读者无法追溯。
4. **push 被拒后放弃** → 写入丢失。fetch → rebase → 重推。
5. **增量更新覆盖原有内容** → 在已有页面追加章节，保留原有内容。
