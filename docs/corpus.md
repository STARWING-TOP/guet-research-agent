# 语料卡（Corpus Card）

> 更新：2026-12-18
> 这份文件回答三个问题：**语料是什么 / 从哪来 / 有什么坑**。

---

## 一句话

**语料 = Chroma 官方文档**：137 个 Markdown 文件，来自 GitHub 仓库
`chroma-core/chroma` 的 `docs/` 目录（站点源码在 `mintlify/` 下）。

---

## 来源与获取

| 项 | 内容 |
|---|---|
| 仓库 | `https://github.com/chroma-core/chroma` |
| 目录 | `docs/`（Chroma 文档站点的源码，MDX/Markdown） |
| 获取方式 | **codeload 整包 zip**（22.7 MB）→ 只取 `docs/` 放进 `data/raw/chroma-docs/` |
| 时间 | 2026-12-09 21:53 |
| 为什么不用 `git clone` | 当时 GitHub 直连超时，codeload 可通 |
| 为什么选它 | ① 语料公开、免费、Markdown 干净 ② 面试官是开发者、自己就是用户 ③ **W4 用的就是 Chroma**（我是真用户） |

> 垂域决策记录：`docs/week2.md` §0「垂域已定（开源项目文档 + issue 问答）」。

---

## 形态与位置

```
data/raw/chroma-docs/            原始语料（137 个 md/mdx，正文约 768 KB；整目录 9.6 MB 含图片）
  ├─ mintlify/                   文档正文
  │    ├─ docs/                  collections / querying / overview …
  │    ├─ cloud/                 schema / search-api / features …
  │    ├─ reference/             python / js / typescript API 参考
  │    └─ …
  ├─ assets/                     图片（不进 chunks）
  └─ scripts/
data/raw/chunks.jsonl            清洗 + 切块后的 1547 条
data/index/embeddings.npz        1547 × 1024 的向量（6053 KB）
data/index/chroma/               Chroma 数据库（chroma.sqlite3 + HNSW 索引文件）
data/models/bge-m3/              向量模型（2.1 GB）
data/models/bge-reranker-v2-m3/  精排模型（2.2 GB）
```

**这些目录都在 `.gitignore` 里**（不进公开仓库）：
`data/raw/*`、`data/index/*`、`data/models/`。

---

## 切块参数（`scripts/clean_corpus.py`）

| 参数 | 值 | 说明 |
|---|---|---|
| `CHUNK_SIZE` | **512 字符** | 每块最多 512 字符 |
| `CHUNK_OVERLAP` | **64 字符** | 相邻块重叠 64（避免语义被切断） |
| `MIN_CHUNK_CHARS` | **80 字符** | 短于 80 的块丢掉 |
| 目标块数 | `--target 2000` → 实际产出 **1547 块** | 来自 **132 个文件** |

**条目格式**（`chunks.jsonl` 每行）：

```json
{"source": "mintlify/docs/collections/manage-collections.mdx", "index": 0, "text": "..."}
```

- `source` = 相对路径（引用 `[1][2]` 要靠它反查原文）
- `index` = 该文件里的第几块
- `text` = 切好的正文

**统计**：1547 块，平均 493 字符，中位数 512，最短 80、最长 512。

---

## 复现步骤

```powershell
cd F:\Projects\guet-research-agent

# 1. 拿语料（git clone 可能被墙 → 用 codeload zip）
curl.exe -L -o chroma-main.zip https://codeload.github.com/chroma-core/chroma/zip/refs/heads/main
# 解压后把 docs/ 内容复制到 data/raw/chroma-docs/

# 2. 清洗 + 切块
uv run python scripts/clean_corpus.py --src data/raw/chroma-docs --out data/raw/chunks.jsonl --target 2000

# 3. 向量化（bge-m3）
uv run --extra rag python scripts/embed.py --limit 2000

# 4. 建 Chroma 库
uv run --extra rag python scripts/vectorstore.py
```

---

## 已知问题（审出来的）

| # | 问题 | 处理 |
|---|---|---|
| 1 | **100 块样本只覆盖 10/137 个文件**（按字母序切满就停）→ 真正讲 "create collection" 的 `manage-collections.mdx` 根本不在库里 | 扩到全量 1547 块 / 132 文件 |
| 2 | `cloud/guides/build/agentic-search.mdx` 混进了一大段**文学批评论文的参考文献**（不是 Chroma 文档） | 待办：加"参考文献/目录过滤" |
| 3 | Markdown **表格被 512 字符固定切片切断**（`| Equal | == |` 这种半行） | 待办：改成**按标题切分**（语义切分） |
| 4 | **issue 部分还没抓**（原计划"docs + issue"，现在只有 docs） | 可选：issue 是天然问答对，适合做评测集 |

> 第 2、3 两条已记为 W5 的改进项。

---

## 红线（取语料时守的规矩）

- 只取**公开可访问**的内容（开源仓库官方 zip）
- 不含学号 / 手机号 / 成绩等个人信息
- **不写爬虫批量抓**（用官方 zip / API）
- 原始语料只放 `data/raw/`（gitignored，不进公开仓库）

---

## 面试时的三句话

> 「语料是 Chroma 的官方文档 137 个 Markdown，用正则洗掉 front matter / HTML / 链接后，
> 切成 1547 个 512 字的块（overlap 64、丢弃 <80 字的）。
> 选它是因为我自己就在用 Chroma，文档公开干净，面试官也是这类工具的用户。
> 向量是提前离线算好存进 Chroma 的。」
