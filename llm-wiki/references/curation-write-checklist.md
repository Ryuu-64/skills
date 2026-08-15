# Write Checklist

开始写入前，先按 `references/repository-discovery.md` 确认 `LLM_WIKI_ROOT`。以下所有路径都相对于 `LLM_WIKI_ROOT`，不能相对于开线程时所在工程。

每次接入新资料或沉淀新知识时，优先完成以下步骤：

1. 判断是否需要 source 页：对话捕获、原始资料、外部 URL、研究记录进入 `sources/<中文主题>/<中文标题>.md`；文件名不保留日期前缀，frontmatter `title` 必须与文件名严格一致（不含 `.md`）。尚未结构化或仍需脱敏时先进入 `inbox/`。纯规则维护或已有页面小修不强制新建 source。
2. 判断是否需要 wiki 页：对话或 research 的“沉淀/保存”默认只到 source；只有用户明确要求新增或更新 wiki，且 `references/conversation-capture.md` 的来源、claim 核验、综合增量、去重落点和质量门禁全部通过时，才写 `wiki/<中文主题分类>/<中文主题名>.md`。`wiki/` 下主题文件夹名、文件名、frontmatter `title`、一级标题和导航显示文本默认中文，英文术语放入 `aliases`；没有自然中文译名、正式名称本身就是英文、或分类本身是协议/API/产品名时才保留英文。
3. 新增或重命名主题时更新 `index.md`；移动既有 source 时同步修复 wikilink、Markdown 相对链接、来源目录和相关 wiki 来源段。只改已有页面局部内容时，确认现有导航仍可到达；结构整理不改写来源正文。
4. 有实质写入时按 `references/log-maintenance.md` 写日志：一次用户任务或一次 pipeline run 合并为一个顶层事件，不按页面逐条写；写完运行 `npx tsx scripts/archive-log.ts --check`，需要轮转且门禁通过时再用 `--apply`。
5. 写入 `wiki/`、`index.md`、`log.md` 和维护说明时默认使用中文；英文来源先翻译、综合并改写为中文结论，专有名词、代码符号、文件名和必要短引文可保留英文。
6. 写入 `wiki/` 时按 `references/wiki-writing-style.md` 做 Wiki Voice Review：
   - 新增标题是否能脱离当前对话独立存在？
   - `wiki/` 下主题文件夹名、文件名、frontmatter `title`、一级标题和导航显示文本是否中文优先，而不是沿用英文文件名或来源标题？
   - 是否有问句式、回答式、聊天式标题？
   - 正文第一段是否是定义/结论/边界，而不是对用户问题的承接？
   - 用户问题是否已转译为概念页结构？
   - 英文来源是否已被消化为中文知识结构，而不是直接生成英文正文？
7. 若对应 source 较单薄，不补造 source 厚度；先收窄 wiki 结论，标出证据边界、版本或适用场景，必要时把页面/小节标为 `draft`、`seed` 或 `needs-sources` 并留下待补来源项。
8. 写入前做脱敏检查。
9. 用户要求提交、推送、同步或发布时，按 `references/git-operations.md` 的 Git 规则 commit + push。
