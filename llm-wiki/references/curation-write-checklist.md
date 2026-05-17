# Write Checklist

开始写入前，先按 `references/repository-discovery.md` 确认 `LLM_WIKI_ROOT`。以下所有路径都相对于 `LLM_WIKI_ROOT`，不能相对于开线程时所在工程。

每次接入新资料或沉淀新知识时，优先完成以下步骤：

1. 判断是否需要 source 页：原始资料、外部 URL、研究记录进入 `sources/YYYY-MM-DD-<topic>.md`；纯规则维护或已有页面小修不强制新建 source。
2. 判断是否需要 wiki 页：长期复用的结论进入 `wiki/<category>/<Topic>.md`；短期待处理内容可先进入 `inbox/`。
3. 新增或重命名主题时更新 `index.md`；只改已有页面局部内容时，确认现有导航仍可到达。
4. 有实质写入时追加 `log.md`。
5. 写入前做脱敏检查。
6. 按 `SKILL.md` 的 Git 规则 commit + push。
