"""Day 14 练习：Chroma 建库 + 检索（W4 第 2 天）

跑法：
    uv run --extra rag pytest tests/test_vectorstore.py -q      # 离线（内存库，秒级）
    uv run --extra rag pytest -q                                # 全量：写完应该是 267 passed
    uv run --extra rag python scripts/vectorstore.py          # 真跑：读 npz + chunks 建库 → 查一句

昨天 `embed.py` 产出了 `data/index/embeddings.npz`（100×1024 的向量）。
今天把它放进 Chroma（一个真正的向量数据库），然后写一个 `search()`。

**今天要理解的事**：向量数据库帮你做两件手工做起来麻烦的事
    1. 把向量 + 原文 + 元数据（出处）**存在一起**，能增删
    2. 用 **索引**（这里是 HNSW）做"最近邻"，不用每次全量 `@`

2 个 TODO：

    起点（骨架原样，3 条测试自带就绿）                      251 → 254
    A 组 index_chunks()：把 100 条写进 collection           254 → 260
    B 组 search()：查一句，转成 [{text, source, score}]      260 → 267

C++ 对照：
    std::map<std::string, Entry>   → collection（内部是 HNSW 索引）
    写个 for 循环 add 进去           → collection.add(ids=[...], embeddings=[...], …)
    自己算相似度 + sort              → collection.query(query_embeddings=[...], n_results=k)

三条重点：
    1. **要带 metadata**：每块存上 `source`，否则检索出来的片段你不知道出处，
       后面**引用 [1][2] 就做不了**（这是项目的核心卖点）。
    2. **distance 越小越像**：Chroma 返回的是"距离"（余弦距离 = 1 - 相似度），
       所以**排序是升序**、分数要 `1 - distance` 才算相似度。这是最容易搞反的地方。
    3. **集合名有要求**：3–512 个字符，只能 `a-zA-Z0-9._-`，首尾必须是字母数字。
       写 `t` 会报 InvalidArgumentError。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import chromadb
import numpy as np
from chromadb.api.models.Collection import Collection

COLLECTION_NAME = "chroma-docs"
"""集合名：3–512 字符、字母数字开头结尾，只能含 a-zA-Z0-9._-"""

ROOT = Path(__file__).resolve().parents[1]
"""项目根目录。所有相对路径都从它算起 —— 这样在任何工作目录下运行都找得到文件。"""


# ======================================================================
# 已写好：建一个 collection（cosine 距离）
# ======================================================================
def make_collection(client: Any, name: str = COLLECTION_NAME) -> Collection:
    """拿到（或新建）一个 collection，并设置用余弦距离。

    为什么必须设 cosine：Chroma 默认是 l2（欧氏距离）。
    我们是归一化过的向量，用 cosine 语义更对。
    """
    return client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})


# ======================================================================
# A 组：把 chunks + 向量写进库
# ======================================================================
def index_chunks(
    collection: Collection,
    chunks: list[dict[str, Any]],
    vectors: np.ndarray,
) -> int:
    """把 100 条语料写进 collection，返回写入条数。

    要求：
        1. 每条 chunk 一个 **唯一 id** —— 建议 `f"{source}#{index}"`
        2. `documents` 传原文（`chunk["text"]`）
        3. `metadatas` 至少带 `{"source": ...}`（后面引用要用）
        4. `embeddings` 传向量（**转成 list**，Chroma 要 python list 或 ndarray）
        5. 数量对不上（len(chunks) != len(vectors)）要抛 ValueError

    提示（约 8 行）：
        if len(chunks) != len(vectors):
            raise ValueError("chunks 和 vectors 数量不一致")
        ids = [f"{c['source']}#{c['index']}" for c in chunks]
        collection.add(
            ids=ids,
            embeddings=np.asarray(vectors, dtype=np.float32),
            documents=[c["text"] for c in chunks],
            metadatas=[{"source": c["source"]} for c in chunks],
        )
        return len(chunks)

    逐行解释：
        ids          ← 每条必须唯一；用 source + index 组合最稳（同文件不同块）
        embeddings   ← (n, 1024) 数组；Chroma 会自己存
        documents    ← 原文，检索时直接拿回
        metadatas    ← 每条的元数据字典；一定要放 source（后面拼 [1][2] 引用）
        return len   ← 便于调用方打日志

    坑：如果你重复调用 add 同样的 id，Chroma 会报 "DuplicateID"; 重跑时先删集合。
    """
    # TODO(你·A1): 约 8 行
    if len(chunks)!=len(vectors):
        raise ValueError("chunks和vectors数量不一致")
    ids=[f"{c['source']}#{c['index']}"for c in chunks]
    collection.add(
        ids=ids,
        embeddings=np.asarray(vectors,dtype=np.float32),
        documents=[c["text"]for c in chunks],
        metadatas=[{"source":c["source"]}for c in chunks],

    )
    return len(chunks)

# ======================================================================
# B 组：检索
# ======================================================================
def search(
    collection: Collection,
    query_vec: np.ndarray,
    k: int = 5,
) -> list[dict[str, Any]]:
    """查一句，返回最多 k 条：[{"text", "source", "score"}, ...]，按相似度从高到低。

    要求：
        1. `collection.query(query_embeddings=[...], n_results=k)`
        2. 把返回的结构（list of list）**摊平**成一条条 dict
        3. **score = 1 - distance**（Chroma 返回的是余弦距离）
        4. 按 score 降序（其实 distances 已经升序了，但别依赖这个）
        5. 集合为空时返回 []

    提示（约 10 行）：
        result = collection.query(
            query_embeddings=[list(map(float, query_vec))],
            n_results=k,
        )
        docs = result["documents"][0]
        metas = result["metadatas"][0]
        dists = result["distances"][0]
        out = [
            {"text": d, "source": m["source"], "score": 1.0 - float(dist)}
            for d, m, dist in zip(docs, metas, dists, strict=True)
        ]
        return sorted(out, key=lambda x: x["score"], reverse=True)

    逐行解释：
        query_embeddings=[q]      ← **外层要再包一层 list**（支持多 query 批量）
        ["documents"][0]          ← 结果按 query 分组，我们只查了一句 → 取 [0]
        zip(docs, metas, dists)   ← 三条并排走，一次拼成一个 dict
        1.0 - dist                ← ★ distance = 1 - cosine 相似度，所以反过来才是分数
        sorted(..., reverse=True) ← 保险起见再排一次（Chroma 通常已升序）

    坑：`query_vec` 是 numpy 数组 → `list(map(float, ...))` 转成 python float 列表，
    Chroma 对 numpy 标量有时不认。
    """
    # TODO(你·B1): 约 10 行
    result = collection.query(
            query_embeddings=[list(map(float, query_vec))],
            n_results=k,
        )
    docs = result["documents"][0]
    metas = result["metadatas"][0]
    dists = result["distances"][0]
    out = [
            {"text": d, "source": m["source"], "score": 1.0 - float(dist)}
            for d, m, dist in zip(docs, metas, dists, strict=True)
        ]
    return sorted(out, key=lambda x: x["score"], reverse=True)



# ======================================================================
# 已写好：从磁盘加载数据
# ======================================================================
def load_inputs(chunks_path: Path, vectors_path: Path) -> tuple[list[dict[str, Any]], np.ndarray]:
    """读 Day 11 的 chunks.jsonl 和昨天的 embeddings.npz。"""
    import json

    lines = chunks_path.read_text(encoding="utf-8").splitlines()
    chunks = [json.loads(line) for line in lines if line.strip()]
    data = np.load(vectors_path, allow_pickle=False)
    return chunks, data["vectors"]


# ======================================================================
# 真跑：建库 → 查一句
# ======================================================================
def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", default=ROOT / "data/index/chroma", type=Path)
    parser.add_argument("--query", default="how to create a collection")
    parser.add_argument("--k", default=5, type=int)
    args = parser.parse_args()

    chunks, vectors = load_inputs(
        ROOT / "data/raw/chunks.jsonl", ROOT / "data/index/embeddings.npz"
    )
    print(f"{len(chunks)} 条 chunks，{vectors.shape} 向量")

    client = chromadb.PersistentClient(path=str(args.index_dir))
    # 重跑时先清掉旧集合，避免 DuplicateID
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = make_collection(client)
    n = index_chunks(collection, chunks, vectors)
    print(f"写入 {n} 条 → {collection.count()} 条在库里")

    # 查询向量：临时用 bge-m3（真实模型 2.2GB，这里复用昨天那份）
    from sentence_transformers import SentenceTransformer

    local = ROOT / "data" / "models" / "bge-m3"
    model = SentenceTransformer(str(local))
    q = model.encode([args.query], normalize_embeddings=True)[0]

    for i, hit in enumerate(search(collection, q, k=args.k), start=1):
        print(f"  [{i}] {hit['score']:.3f}  {hit['source']}  {hit['text'][:50]!r}")
    return 0


# ======================================================================
# 自测题
#   1. 为什么 metadata 里一定要放 source？
#   2. Chroma 返回的是 distance 还是 similarity？怎么转成相似度？
#   3. 为什么 query_embeddings 外面还要套一层 list？
# ======================================================================


if __name__ == "__main__":
    sys.exit(main())
