# Runtime and Cross-Platform Portability

当 skill 直接运行或分发脚本、系统命令，或修改文件系统时，跨平台可移植性是设计输入，不是实现完成后的补充说明。对 Windows、macOS、Linux 的明确承诺称为跨平台支持；不得把整个 skill 笼统称为“平台无关”。只有不应随宿主 OS、`Path` flavor 或路径表示变化的局部机制，才称为宿主平台无关或平台无关。

## 先冻结支持契约

skill-writing 自身分发的所有 Python 脚本固定使用 **Python 3.14.6**。
这不是最低版本或兼容范围：3.14.6 是唯一受支持版本。公开入口必须在执行
任何校验、模型调用或文件操作前核对完整的 major/minor/patch；不匹配时
立即停止并报告要求版本和实际版本。shell 中 `python3` 或 `python3.14` 的
解析结果不能替代该检查，PyYAML 也必须安装到同一个 3.14.6 解释器环境。

实现前写清：

- 跨平台支持的操作系统与最低版本；Windows、macOS、Linux 必须逐项列出，没有证据的平台标为 `unknown`，不要默认包含。
- 每个平台需要的 runtime、shell、系统命令和安装前提。
- 所有平台共享的公共行为，以及确实需要 adapter 的平台差异。
- 路径、大小写、Unicode、空格、换行、权限、symlink/junction、原子替换和失败回滚中哪些会影响该 skill。

通用描述不自动等于跨平台支持，但也不能由隐含的单平台实现支撑。只有两条有效路径：

1. 收窄 `description` / `compatibility`，只承诺已实现和验证的平台。
2. 保留多平台范围，提供可移植核心或明确 adapter，并逐平台验证。

如果 bundled script 只是可选 helper，也必须说明不使用它时的公共路径；否则它仍属于运行依赖。

## 实现选择

优先选择所有目标平台已有的 runtime 和单一公共接口。平台 wrapper 应薄，只负责启动同一个核心，不复制业务规则。

文件系统变更默认使用：

1. dry-run 产生确定性计划；
2. 写入临时 sibling；
3. 校验临时产物；
4. 把旧目标移动到可恢复 archive；
5. 提升临时产物；
6. 失败时恢复旧目标并报告未完成。

不要用“先删除目标，再复制来源”实现更新。路径解析后拒绝源/目标相同、互相嵌套或 archive 落入 source 的危险拓扑。

## 宿主平台无关的规范化哈希

凡目录、包或快照哈希会被持久化、跨运行比较或写入 baseline，必须使用 canonical POSIX relative-path serialization/sorting，并遵守同一字节契约：

1. 从声明的逻辑根目录枚举文件并应用明确、稳定的包含/排除规则；哈希载荷不得包含盘符、绝对根目录或宿主临时路径。
2. 先对每个文件计算相对根目录的路径，再用 `relative_path.as_posix()` 序列化为 `/` 分隔的规范字符串。拒绝绝对路径和逃逸根目录的 `..`；不得把 `str(Path)` 或宿主分隔符写入载荷。
3. 路径的拼写、大小写和 Unicode code points 原样保留，不做 case folding 或 Unicode normalization；规范路径字符串用 UTF-8 编码。跨平台支持的包不得依赖目标平台无法同时表示的大小写碰撞文件名。
4. 按规范 POSIX 相对路径字符串排序，再读取和哈希文件；禁止直接 `sorted(Path)`、按枚举顺序哈希，或使用宿主文件系统的比较语义。
5. 每项按 `path_utf8 + NUL + lowercase_ascii_sha256(raw_file_bytes) + NUL` 进入目录/包 SHA-256。文件内容按原始字节哈希，不经文本解码、换行转换或 Unicode normalization；空集合是标准 SHA-256 空载荷。
6. 因为内容字节是契约的一部分，LF 与 CRLF 是真实的内容差异。仓库必须用精确的 `.gitattributes` 文本类型规则固定参与哈希的 tracked 文本为 LF，并避免把二进制标为 text；哈希实现本身不得静默归一化 EOL 来掩盖漂移。

这个局部机制可由 Windows/POSIX `PurePath` 表示、固定 manifest 与原始字节 fixture 证明为宿主平台无关；这种 deterministic regression evidence 只证明规范化属性，不替代任何目标平台的 fresh executable evidence。

## 跨平台测试/证据矩阵

每个声明跨平台支持的平台都要记录：

| 平台 | runtime/shell | 正常路径 | 失败路径 | 文件系统语义 | 结果 |
| --- | --- | --- | --- | --- | --- |
| Windows | 实际版本 | command + exit | command + exit | path/case/junction/replace | pass/fail/unknown |
| macOS | 实际版本 | command + exit | command + exit | path/case/symlink/permission | pass/fail/unknown |
| Linux | 实际版本 | command + exit | command + exit | path/case/symlink/permission | pass/fail/unknown |

最低覆盖：

- dry-run 零写入；
- missing、mismatch、extra、preserved；
- 路径含空格和 Unicode；
- 平台路径分隔符与大小写碰撞；
- symlink/junction 或明确拒绝策略；
- 复制、校验、archive、promote 任一步失败后的恢复；
- 多 target 和 archive 冲突；
- source fingerprint 在 apply 前后不变。

同一套跨平台测试可以复用，但必须在每个声明平台实际执行。每个平台都要留下 fresh command、exit code、正常路径和有意义的失败路径证据；任一缺失都使该平台保持 `unknown`。只有 cases YAML、宿主平台无关规范化哈希的 deterministic regression evidence、另一个平台的结果、静态代码阅读或“该 runtime 理论上可移植”都不能替代目标平台运行证据。
