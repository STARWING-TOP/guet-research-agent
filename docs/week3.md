# W4 · RAG 底座（12/15 – 12/20）

> **本周目标（M3，12/20）**：检索能返回带出处的片段，**召回率@5 有数字**。
> 语料已经有了：`data/raw/chunks.jsonl`（100 块，Chroma 文档）。
> **时间紧**：12/26 首投，本周是最后一个能补项目的整周。

## 本周日历

| 日期 | 主线 | 验收 |
|---|---|---|
| 12/15 一 | bge-m3 embedding（装依赖 + 100 块 → 向量） | 一句 query 能取 top5 |
| 12/16 二 | Chroma 建库 + `search()` | 返回 (text, source, score) |
| 12/17 三 | rerank（粗召回 top20 → 精排 top5） | 有分数对照 |
| 12/18 四 | 评测集 20 条 + 召回率@5 脚本 | **M3 的数字** |
| 12/19 五 | 检索接进 agent（新工具 `retrieve`）+ 引用 | 回答带 [1][2] |
| 12/20 六 | **M3 验收** + 缓冲 | 数字 + 20 条评测 |

---

## Day 13 · bge-m3 embedding（12/15 一）

**读**（20 分钟）：

| # | 材料 | 读哪部分 | 读完要能答 |
|---|---|---|---|
| 1 | `F:\Projects\python-playground\notes\day13-embedding.md` | §1–§4 | 为什么归一化后能用点积算余弦 |
| 2 | `scripts\embed.py` 顶部 docstring | 两个 TODO 的要求 | 为什么测试不加载模型 |

**学**
- embedding = 文本 → 固定维度向量（bge-m3 是 **1024 维**）；语义近 → 向量近
- 相似度：余弦相似度；**归一化后退化成点积** → 一次矩阵乘算完整库
- 为什么选 bge-m3：本地免费、**中英多语言**（语料英文 / 中文提问也能配）、1024 维
- **批量** encode（`batch_size=8`）：一条条调会慢 1–2 个数量级
- 依赖注入：`encoder` 是参数 → 测试传假的、真跑传 `model.encode`
- 坑：`HF_ENDPOINT=https://hf-mirror.com`（不走镜像连不上）；torch 必须是 **cu128**（RTX 5050 = sm_120）

**写**：`scripts/embed.py`（2 个 TODO）
1. `encode_texts(encoder, texts, batch_size)` —— 分批编码 → `(n, 1024)` float32
2. `cosine_topk(query_vec, matrix, k)` —— 归一化 → 点积 → 排序取 top-k

**环境已就绪（12/15 实测）**：torch 2.11.0+cu128（CUDA 可用，RTX 5050）、bge-m3 模型在 `data/models/bge-m3`（2166MB，gitignored）、跨语言相似度实测 0.94 / 0.43。

**验收**
```powershell
uv run pytest -q            # 238 → 251
uv run python scripts/embed.py --limit 100   # 生成 data/index/embeddings.npz
```

**坑**：`0` 向量除零 → `+ 1e-12`；空输入 → `np.zeros((0, DIM))`（vstack 空列表会报错）；
`argsort` 是升序，要 `[::-1]`。

**commit**：`day13: bge-m3 向量化（100 chunk）`

---

## Day 14 · Chroma 建库 + search（12/16 二）

**读**（15 分钟）：

| # | 材料 | 读哪部分 | 读完要能答 |
|---|---|---|---|
| 1 | `scripts\vectorstore.py` 顶部 docstring | 2 个 TODO + 三条重点 | `distance` 和相似度什么关系 |
| 2 | 昨天 `data/index/embeddings.npz` | shape (100, 1024) | 向量存在哪、怎么来的 |

**学**
- `chromadb.PersistentClient(path=...)` 持久化；`get_or_create_collection` 建集合（名字 3-512 字符）
- `collection.add(ids=, embeddings=, documents=, metadatas=)`：**id 必须唯一**（`source#index`）
- `collection.query(query_embeddings=[q], n_results=k)` → 外层 list（支持批量）
- **`distance` 越小越像**（cosine 距离 = 1 − 相似度）→ `score = 1 - distance`，排序升序
- metadata 必须存 `source` → 后面引用 `[1][2]` 靠它
- 重跑前 `delete_collection`，否则 DuplicateID

**写**：`scripts/vectorstore.py`（2 个 TODO）
1. `index_chunks`（~8 行）—— 数量校验 + id 生成 + add
2. `search`（~10 行）—— query + 摊平 + score + 排序

**验收**
```powershell
uv run --extra rag pytest -q        # 254 → 267
uv run --extra rag python scripts/vectorstore.py   # 查 "how to create a collection"
```

**坑**：Chroma 返回的是 `distance` 不是相似度；`query_embeddings=[q]` 外层要再包一层；
`zip` 要写 `strict=True`（ruff B905）。

**commit**：`day14: Chroma 建库 + search`

---

## Day 15 · rerank（cross-encoder）（12/17 三）

**读**（15 分钟）：`F:\Projects\python-playground\notes\day15-rerank.md` §1–§4

**学**
- bi-encoder（bge-m3）：分开编码、可预计算、**快但糙** → "意思像"不等于"切题"
- cross-encoder（bge-reranker）：**问题和文档拼在一起**过模型，逐对打分 → **准但慢**
- 两阶段：粗召回 20（Chroma）→ 精排 5（reranker）
- `bge-reranker-v2-m3`：XLM-R + 1 维分类头，输出 **logit**（可正可负，越大越相关）
- `{**c, "rerank_score": s}`：字典展开加字段、**不改原对象**
- `zip(..., strict=True)`：个数不齐要报错，别悄悄少算

**写**：`scripts/rerank.py`（1 个 TODO，约 6 行）
- `rerank(scorer, query, candidates, k)`：pairs → 打分 → 加字段 → 排序 → 取前 k

**验收**
```powershell
uv run --extra rag pytest -q        # 270 → 279
uv run --extra rag python scripts/rerank.py
```

**坑**：空候选要早退（别白调 scorer）；排序前不用 sigmoid（logit 大小已够排序）；
`{**c, ...}` 是新字典，不会污染调用方数据。

**commit**：`day15: cross-encoder rerank`

---

## Day 16 · 20 条评测集 + 召回率@5（12/18 五）

**读**（15 分钟）：`F:\Projects\python-playground\notes\day16-eval.md`
（指标定义 / 评测集怎么造 / 怎么看数字）

**学**
- **recall@5** = 20 题里，top-5 至少有一条来自 gold 文件的题数 ÷ 20
- **MRR@5** = 第一个命中排第几的倒数（第 1 名 1.0，第 2 名 0.5），取平均
- **粗召回 top-20 的 recall 是上限** — rerank 只能在这 20 条里挑，粗召回没捞到的它救不了
- 评测集 20 条：18 条英文 + 2 条中文（跨语言，测 bge-m3 的多语言能力）
- gold 只能标「**最直接回答**那篇」；多篇都算对时用 list

**写**：`scripts/eval_retrieval.py`（2 个 TODO）
1. `hit_at_k(sources, gold_sources, k)` — 1 行（`any(... for s in sources[:k])`）
2. `reciprocal_rank(sources, gold_sources, k)` — 约 5 行（`enumerate(..., start=1)` → 1/rank）

**验收**
```powershell
uv run --extra rag pytest -q                    # 283 → 295 passed
uv run --extra rag python scripts/eval_retrieval.py   # 出数字
```

**参考解跑出来的数字（12/18）**

| 口径 | recall@k | MRR@k |
|---|---|---|
| 粗召回 top-20（上限） | **95.0%** | — |
| 粗召回 top-5 | 90.0% | 0.679 |
| 精排 top-5 | 90.0% | **0.735** |

- 2 条 miss：q08（full text search）和 q16（cloud search API filtering）
- rerank 把 MRR 从 0.679 提到 0.735（排序更靠前），recall 没变（没捞到的本来就没进候选）
- 数字写进 `eval/results.json`

**坑**：20 题样本小（1 题 = 5%）；gold 标错会直接压数字；两条 miss 可能是"语料里有两篇都答得对"。

**commit**：`day16: 20 条评测集 + 召回率@5（M3 数字）`

---

## Day 17 · retrieve 接进 agent（12/19 六）

**读**（10 分钟）：`src\agent\tools\retrieve.py` 顶部 docstring 三条重点

**学**
- 检索 = 一个普通工具：`@tool(RetrieveArgs)` → 和 `now` / `calculator` 一样注册
- **结果要编号**：返回 `{"hits":[{"id":1,"source":...,"text":...}]}`，模型才能用 `[1][2]` 引用
- **docstring 就是 prompt**：写清"什么时候必须调用"
- **延迟加载**：`agent/rag.py` 在第一次调用时才 import 模型（否则 agent 启动要等 20 秒）
- **导入即注册**：在 `tools/__init__.py` 里加上 `retrieve` → `all_schemas()` 自动带上它

**写**：`src/agent/tools/retrieve.py`（2 个 TODO）
1. `format_hits(hits)` —— 每条加 `id`（从 1 开始），只留 `id/source/text`
2. `retrieve(query, k)` —— `hits = search(query, k)` → `json.dumps({"hits": format_hits(hits)})`

**还要登记**：`src/agent/tools/__init__.py` 里把
`from agent.tools import builtin` 改成 `from agent.tools import builtin, retrieve`

**验收**
```powershell
uv run --extra rag pytest -q                    # 299 → 308 passed
uv run --extra rag python -m agent.cli "怎么创建一个集合"
```

**坑**：`format_hits` 要丢掉 `score`/`rerank_score`（内部字段，别给模型）；
`id` 从 1 开始（模型写 `[1]` 才对得上）；登记后记得 `all_schemas()` 里能看到 `retrieve`。

**commit**：`day17: retrieve 工具接进 agent`

---

## Day 18 · W5 改造①：自检 + 重检索（12/20 日；12/19 晚提前开工）

**读**（10 分钟）：`F:\Projects\python-playground\notes\day18-selfcheck.md`

**学**
- 检索一次不一定够 → 让**模型自己判断**"够不够回答"；不够就**改写 query** 再查（最多 2 次）
- 两道保险：**prompt 写规则**（模型自检）+ **代码设硬上限** `settings.max_retrieves = 2`（兜底）
- `run_agent` 现在返回 `retrieves` —— 本次问题查了几次（CLI 会显示）
- 这是"agent 与 RAG 的分界"：查几次由模型决定，代码只做上限保护

**写**：`src/agent/agent.py` 的 `retrieve_guard`（约 8 行）
- `retrieve_calls <= settings.max_retrieves` → 返回 `None`（放行）
- 超了 → 返回一个 JSON 错误串（模型收到就知道不能再查了）

**验收**
```powershell
uv run --extra rag pytest -q                          # 322 → 327 passed
uv run --extra rag python -m agent.cli "…" --verbose  # 看 retrieves=?
```

**坑**：骨架状态下 ruff 会报 `json` 未使用（填完自动消失）；
"超过上限"不是抛异常，而是**作为 tool 结果**回给模型（和 `Tool.run` 的错误处理一致）。

**commit**：`day18: 自检 + 重检索（W5 改造①）`

---

| 日期 | 主线 | 验收 |
|---|---|---|
| 12/16 二 | Chroma 建库 + search() | 检索返回带出处 |
| 12/17 三 | rerank | 粗召回 vs 精排对照 |
| 12/18 四 | 20 条评测集 + 召回率@5 | **数字** |
| 12/19 五 | retrieve 工具接进 agent + 引用 | [1][2] 可反查 |
| 12/20 六 | **M3 验收** | 数字 + 评测集 |
