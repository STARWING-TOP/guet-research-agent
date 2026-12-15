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

## Day 14–18 · 待补（每天开始前在这里加「学」）

| 日期 | 主线 | 验收 |
|---|---|---|
| 12/16 二 | Chroma 建库 + search() | 检索返回带出处 |
| 12/17 三 | rerank | 粗召回 vs 精排对照 |
| 12/18 四 | 20 条评测集 + 召回率@5 | **数字** |
| 12/19 五 | retrieve 工具接进 agent + 引用 | [1][2] 可反查 |
| 12/20 六 | **M3 验收** | 数字 + 评测集 |
