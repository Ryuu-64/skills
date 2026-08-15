/**
 * Hard lint for llm-wiki.
 * Usage:
 *   node <llm-wiki-skill-root>/scripts/lint-wiki.mjs
 *   node <llm-wiki-skill-root>/scripts/lint-wiki.mjs --hard --json --out reports/wiki-lint.json
 */
import * as fs from "fs";
import * as path from "path";
const WIKI_REQUIRED = ["title", "aliases", "tags", "status", "created", "updated"];
const SOURCE_REQUIRED = [
    "title",
    "source_type",
    "source_url",
    "status",
    "created",
    "reviewed",
    "tags",
];
function parseArgs(argv) {
    const options = { json: false, markdown: false };
    for (let i = 0; i < argv.length; i++) {
        const arg = argv[i];
        if (arg === "--json")
            options.json = true;
        else if (arg === "--markdown")
            options.markdown = true;
        else if (arg === "--out") {
            const value = argv[++i];
            if (!value)
                throw new Error("--out requires a path");
            options.out = value;
        }
        else if (arg === "--hard" ||
            arg === "--all" ||
            arg === "--changed") {
            continue;
        }
        else {
            throw new Error(`Unsupported option in first hard-lint version: ${arg}`);
        }
    }
    return options;
}
function resolveRoot() {
    const root = process.env.LLM_WIKI_ROOT || process.cwd();
    const resolved = path.resolve(root);
    const markers = ["AGENTS.md", "index.md", "logs", "wiki", "sources"];
    const missing = markers.filter((marker) => !fs.existsSync(path.join(resolved, marker)));
    if (missing.length > 0) {
        throw new Error(`LLM_WIKI_ROOT marker missing in ${resolved}: ${missing.join(", ")}`);
    }
    return resolved;
}
function toPosix(value) {
    return value.split(path.sep).join("/");
}
function rel(root, absPath) {
    return toPosix(path.relative(root, absPath));
}
function walk(dir, predicate) {
    const result = [];
    if (!fs.existsSync(dir))
        return result;
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
        const full = path.join(dir, entry.name);
        if (entry.isDirectory()) {
            if (entry.name === ".git")
                continue;
            result.push(...walk(full, predicate));
        }
        else if (entry.isFile() && predicate(full)) {
            result.push(full);
        }
    }
    return result;
}
function readText(absPath) {
    return fs.readFileSync(absPath, "utf8").replace(/^\uFEFF/, "");
}
function lineColumn(text, index) {
    const before = text.slice(0, index);
    const lines = before.split(/\r?\n/);
    return { line: lines.length, column: lines[lines.length - 1].length + 1 };
}
function stripFencedCode(text) {
    const withoutFences = text.replace(/```[\s\S]*?```/g, (match) => "\n".repeat(match.split(/\r?\n/).length - 1));
    return withoutFences.replace(/`[^`\n]*`/g, (match) => " ".repeat(match.length));
}
function parseScalar(value) {
    const trimmed = value.trim();
    if (trimmed === "" || trimmed === "null")
        return null;
    if (trimmed.startsWith("[") && trimmed.endsWith("]")) {
        const inner = trimmed.slice(1, -1).trim();
        if (!inner)
            return [];
        return inner
            .split(",")
            .map((part) => part.trim().replace(/^["']|["']$/g, ""))
            .filter(Boolean);
    }
    return trimmed.replace(/^["']|["']$/g, "");
}
function parseFrontmatter(text) {
    const normalized = text.replace(/^\uFEFF/, "");
    if (!normalized.startsWith("---"))
        return undefined;
    const linesWithEndings = normalized.split(/\r?\n/);
    if (linesWithEndings[0].trim() !== "---")
        return undefined;
    const end = linesWithEndings.findIndex((line, index) => index > 0 && line.trim() === "---");
    if (end < 0)
        return undefined;
    const raw = linesWithEndings.slice(1, end).join("\n");
    const values = new Map();
    const lines = raw.split(/\r?\n/);
    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const keyMatch = /^([A-Za-z0-9_-]+):(?:\s*(.*))?$/.exec(line);
        if (!keyMatch)
            continue;
        const key = keyMatch[1];
        const rest = keyMatch[2] ?? "";
        if (rest.trim() !== "") {
            values.set(key, parseScalar(rest));
            continue;
        }
        const items = [];
        let j = i + 1;
        while (j < lines.length) {
            const itemMatch = /^\s+-\s*(.*)$/.exec(lines[j]);
            if (!itemMatch)
                break;
            items.push(itemMatch[1].trim().replace(/^["']|["']$/g, ""));
            j++;
        }
        values.set(key, items.length > 0 ? items : null);
        i = j - 1;
    }
    return { raw, values };
}
function asArray(value) {
    if (Array.isArray(value))
        return value;
    if (typeof value === "string" && value.trim() !== "")
        return [value.trim()];
    return [];
}
function isIsoDate(value) {
    if (value === null)
        return true;
    if (typeof value !== "string")
        return false;
    if (!/^\d{4}-\d{2}-\d{2}(?:T.+)?$/.test(value))
        return false;
    const timestamp = Date.parse(value.length === 10 ? `${value}T00:00:00Z` : value);
    return Number.isFinite(timestamp);
}
function issue(fields) {
    return { layer: "hard", autofixable: false, ...fields };
}
function buildNotes(root) {
    const noteFiles = [
        ...walk(path.join(root, "wiki"), (file) => file.endsWith(".md")),
        ...walk(path.join(root, "sources"), (file) => file.endsWith(".md")),
    ].sort();
    return noteFiles.map((absPath) => {
        const relPath = rel(root, absPath);
        const relNoExt = relPath.replace(/\.md$/i, "");
        return {
            absPath,
            relPath,
            relNoExt,
            basename: path.basename(absPath, ".md"),
            frontmatter: parseFrontmatter(readText(absPath)),
        };
    });
}
function addIdentity(identity, key, relPath) {
    const normalized = key.trim().replace(/\.md$/i, "").toLowerCase();
    if (!normalized)
        return;
    if (!identity.has(normalized))
        identity.set(normalized, new Set());
    identity.get(normalized).add(relPath);
}
function buildIdentity(notes) {
    const identity = new Map();
    for (const note of notes) {
        addIdentity(identity, note.basename, note.relPath);
        addIdentity(identity, note.relNoExt, note.relPath);
    }
    return identity;
}
function lintFrontmatter(notes) {
    const issues = [];
    for (const note of notes) {
        const isWiki = note.relPath.startsWith("wiki/");
        const required = isWiki ? WIKI_REQUIRED : SOURCE_REQUIRED;
        if (!note.frontmatter) {
            issues.push(issue({
                code: "FRONTMATTER_MISSING",
                severity: "error",
                file: note.relPath,
                message: "Markdown file is missing frontmatter.",
                suggestion: `Add required ${isWiki ? "wiki" : "source"} frontmatter.`,
            }));
            continue;
        }
        for (const key of required) {
            if (!note.frontmatter.values.has(key)) {
                issues.push(issue({
                    code: "FRONTMATTER_FIELD_MISSING",
                    severity: "error",
                    file: note.relPath,
                    target: key,
                    message: `Frontmatter missing required field: ${key}.`,
                    suggestion: `Add ${key} to frontmatter.`,
                }));
            }
        }
        for (const key of isWiki ? ["created", "updated"] : ["created", "reviewed"]) {
            if (note.frontmatter.values.has(key) && !isIsoDate(note.frontmatter.values.get(key))) {
                issues.push(issue({
                    code: "FRONTMATTER_INVALID_DATE",
                    severity: "warning",
                    file: note.relPath,
                    target: key,
                    message: `Frontmatter date field is not a plain ISO date/datetime: ${key}.`,
                    suggestion: "Prefer yyyy-mm-dd for new substantive updates; old pages are reported as warnings.",
                }));
            }
        }
    }
    return issues;
}
function lintIdentity(identity) {
    const issues = [];
    for (const [key, paths] of identity.entries()) {
        if (paths.size <= 1)
            continue;
        const files = [...paths].sort();
        issues.push(issue({
            code: "NOTE_IDENTITY_COLLISION",
            severity: "error",
            file: files[0],
            target: key,
            message: `Note identity resolves to multiple files: ${files.join(", ")}.`,
            suggestion: "Rename a file, title, or alias so wikilink resolution is deterministic.",
        }));
    }
    return issues;
}
function lintIdentityHints(notes, baseIdentity) {
    const hintIdentity = new Map();
    for (const note of notes) {
        const title = note.frontmatter?.values.get("title");
        if (typeof title === "string")
            addIdentity(hintIdentity, title, note.relPath);
        for (const alias of asArray(note.frontmatter?.values.get("aliases"))) {
            addIdentity(hintIdentity, alias, note.relPath);
        }
    }
    const issues = [];
    for (const [key, paths] of hintIdentity.entries()) {
        if (paths.size <= 1)
            continue;
        const files = [...paths].sort();
        const basePaths = baseIdentity.get(key);
        if (basePaths && basePaths.size === 1)
            continue;
        issues.push(issue({
            code: "NOTE_IDENTITY_HINT_COLLISION",
            severity: "warning",
            file: files[0],
            target: key,
            message: `Title or alias identity is shared by multiple files: ${files.join(", ")}.`,
            suggestion: "Consider making titles or aliases unique before enabling alias-based hard resolution.",
        }));
    }
    return issues;
}
function resolveWikilinkTarget(identity, target) {
    const normalized = target.trim().replace(/\.md$/i, "").toLowerCase();
    return identity.get(normalized);
}
function lintWikilinks(root, identity) {
    const issues = [];
    const mdFiles = [
        path.join(root, "index.md"),
        ...walk(path.join(root, "wiki"), (file) => file.endsWith(".md")),
        ...walk(path.join(root, "sources"), (file) => file.endsWith(".md")),
    ].filter((file) => fs.existsSync(file));
    for (const absPath of mdFiles) {
        const relPath = rel(root, absPath);
        const text = readText(absPath);
        const scanText = stripFencedCode(text);
        const re = /(?<!!)(?<!\\)\[\[([^\]]+)\]\]/g;
        for (const match of scanText.matchAll(re)) {
            const raw = match[1];
            const targetPart = raw.split("|")[0].split("#")[0].trim();
            if (!targetPart)
                continue;
            const resolved = resolveWikilinkTarget(identity, targetPart);
            const pos = lineColumn(scanText, match.index ?? 0);
            if (!resolved) {
                issues.push(issue({
                    code: "WIKI_LINK_MISSING",
                    severity: "error",
                    file: relPath,
                    line: pos.line,
                    column: pos.column,
                    target: targetPart,
                    message: "Wikilink target does not resolve to wiki/ or sources/.",
                    suggestion: "Create the target page, update the link, or add a valid alias.",
                }));
            }
            else if (resolved.size > 1) {
                issues.push(issue({
                    code: "WIKI_LINK_AMBIGUOUS",
                    severity: "error",
                    file: relPath,
                    line: pos.line,
                    column: pos.column,
                    target: targetPart,
                    message: `Wikilink target resolves to multiple files: ${[...resolved].sort().join(", ")}.`,
                    suggestion: "Use a path-qualified wikilink or remove the identity collision.",
                }));
            }
        }
    }
    return issues;
}
function isExternalHref(href) {
    return /^(https?:|mailto:|app:|file:|obsidian:|#)/i.test(href);
}
function normalizeHref(raw) {
    return raw.trim().split(/\s+/)[0].replace(/^<|>$/g, "");
}
function lintMarkdownRelativeLinks(root) {
    const issues = [];
    const mdFiles = walk(root, (file) => file.endsWith(".md"));
    const re = /(?<!!)\[[^\]]*]\(([^)]+)\)/g;
    for (const absPath of mdFiles) {
        const relPath = rel(root, absPath);
        const dir = path.dirname(absPath);
        const text = readText(absPath);
        const scanText = stripFencedCode(text);
        for (const match of scanText.matchAll(re)) {
            const href = normalizeHref(match[1]);
            if (!href || isExternalHref(href))
                continue;
            const pathPart = href.split("#")[0];
            if (!pathPart)
                continue;
            const decoded = decodeURIComponent(pathPart);
            const target = path.resolve(dir, decoded);
            if (!fs.existsSync(target)) {
                const pos = lineColumn(scanText, match.index ?? 0);
                issues.push(issue({
                    code: "MARKDOWN_RELATIVE_LINK_MISSING",
                    severity: "error",
                    file: relPath,
                    line: pos.line,
                    column: pos.column,
                    target: href,
                    message: "Markdown relative link target does not exist.",
                    suggestion: "Fix the relative path or create the target file.",
                }));
            }
        }
    }
    return issues;
}
function lintNavigationTargets(root, identity) {
    const navFiles = [
        path.join(root, "index.md"),
        path.join(root, "wiki", "知识库", "来源管理", "来源目录.md"),
    ];
    const issues = [];
    for (const absPath of navFiles) {
        if (!fs.existsSync(absPath))
            continue;
        const relPath = rel(root, absPath);
        const text = readText(absPath);
        const scanText = stripFencedCode(text);
        const wikiRe = /(?<!!)(?<!\\)\[\[([^\]]+)\]\]/g;
        for (const match of scanText.matchAll(wikiRe)) {
            const targetPart = match[1].split("|")[0].split("#")[0].trim();
            if (!targetPart)
                continue;
            if (!resolveWikilinkTarget(identity, targetPart)) {
                const pos = lineColumn(scanText, match.index ?? 0);
                issues.push(issue({
                    code: "NAV_TARGET_MISSING",
                    severity: "error",
                    file: relPath,
                    line: pos.line,
                    column: pos.column,
                    target: targetPart,
                    message: "Navigation wikilink target does not exist.",
                    suggestion: "Fix the navigation entry or create the target page.",
                }));
            }
        }
    }
    return issues;
}
function summarize(issues) {
    const errors = issues.filter((item) => item.severity === "error");
    const warnings = issues.filter((item) => item.severity === "warning");
    const lines = [
        "# llm-wiki hard lint",
        "",
        `Errors: ${errors.length}`,
        `Warnings: ${warnings.length}`,
        "",
    ];
    if (issues.length === 0) {
        lines.push("No issues found.");
        return lines.join("\n");
    }
    for (const item of issues.slice(0, 200)) {
        const loc = item.line ? `${item.file}:${item.line}` : item.file;
        lines.push(`- [${item.severity}] ${item.code} ${loc} - ${item.message}${item.target ? ` (${item.target})` : ""}`);
    }
    if (issues.length > 200)
        lines.push(`- ... ${issues.length - 200} more issues`);
    return lines.join("\n");
}
function reportJson(root, issues) {
    return JSON.stringify({
        root,
        generated_at: new Date().toISOString(),
        layers: ["hard"],
        summary: {
            errors: issues.filter((item) => item.severity === "error").length,
            warnings: issues.filter((item) => item.severity === "warning").length,
            issues: issues.length,
        },
        issues,
    }, null, 2);
}
function writeOut(root, outPath, content) {
    const target = path.resolve(root, outPath);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, content, "utf8");
}
function main() {
    const options = parseArgs(process.argv.slice(2));
    const root = resolveRoot();
    const notes = buildNotes(root);
    const identity = buildIdentity(notes);
    const issues = [
        ...lintFrontmatter(notes),
        ...lintIdentity(identity),
        ...lintIdentityHints(notes, identity),
        ...lintWikilinks(root, identity),
        ...lintMarkdownRelativeLinks(root),
        ...lintNavigationTargets(root, identity),
    ].sort((a, b) => a.file.localeCompare(b.file) ||
        (a.line ?? 0) - (b.line ?? 0) ||
        a.code.localeCompare(b.code));
    const errors = issues.filter((item) => item.severity === "error").length;
    const output = options.json ? reportJson(root, issues) : summarize(issues);
    if (options.out)
        writeOut(root, options.out, output);
    if (!options.out || options.json || options.markdown) {
        process.stdout.write(`${output}\n`);
    }
    else {
        process.stdout.write(`${summarize(issues)}\n`);
    }
    return errors > 0 ? 1 : 0;
}
try {
    process.exitCode = main();
}
catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    console.error(`lint-wiki internal error: ${message}`);
    process.exitCode = 2;
}
