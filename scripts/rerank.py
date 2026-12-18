"""Day 15 练习：rerank（粗召回 → 精排）（W4 第 3 天）

跑法：
    uv run --extra rag pytest tests/test_rerank.py -q        # 离线（假 scorer）
    uv run --extra rag pytest -q                             # 全量：写完应该是 279 passed
    uv run --extra rag python scripts/rerank.py              # 真跑：Chroma 取 20 → 精排 5

昨天的现象：问 "how to create a collection"，top1 却是 `collection-forking.mdx`。
**向量检索只懂"意思像"，不懂"哪条更切题"** —— 因为 bge-m3 是 **bi-encoder**
（query 和 document 分开编码，各自变成一个向量），两个向量比一下就算了。

今天的 **cross-encoder**（bge-reranker）不一样：它把 **(query, document) 拼在一起**过模型，
逐对打分。**准，但慢**（20 条就要 20 次前向）——所以只对粗召回的 20 条做精排。

    粗召回 20 条（Chroma，快、糙）  →  cross-encoder 精排  →  取前 5

今天 1 个 TODO：

    rerank(scorer, query, candidates, k)    # 打分 → 排序 → 取前 k

C++ 对照：
    排序 + 取前 k（partial_sort）   → sorted(..., reverse=True)[:k]
    回调函数（std::function）        → scorer 是可注入的参数
    给结构体加字段（wrapper）        → {**c, "rerank_score": s}
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
RERANK_DEPTH = 20
"""粗召回取多少条进来精排（越多越准，但越慢）。"""
TOP_K = 5
"""精排后留下几条交给模型。"""

ROOT = Path(__file__).resolve().parents[1]
"""项目根目录（相对路径都从它算）。"""

Scorer = Callable[[list[list[str]]], Any]
"""打分器：输入 [[query, text], ...]，输出一组分数（每个 pair 一个）。"""


# ======================================================================
# 已写好：把候选拼成 cross-encoder 要的格式
# ======================================================================
def make_pairs(query: str, candidates: list[dict[str, Any]]) -> list[list[str]]:
    """cross-encoder 要的是 [[query, 文本1], [query, 文本2], ...]。"""
    return [[query, c["text"]] for c in candidates]


def sigmoid(x: Any) -> np.ndarray:
    """把原始 score（logit，可正可负）压到 0~1。只为了看起来直观。"""
    return 1.0 / (1.0 + np.exp(-np.asarray(x, dtype=np.float64)))


# ======================================================================
# A 组：rerank
# ======================================================================
def rerank(
    scorer: Scorer,
    query: str,
    candidates: list[dict[str, Any]],
    k: int = TOP_K,
) -> list[dict[str, Any]]:
    """对候选重新打分，返回前 k 条（每条多一个 `rerank_score` 字段）。

    要求：
        1. 用 `make_pairs` 拼成 pairs，交给 `scorer(pairs)` 拿分数
        2. 分数个数要和候选个数一致（不一致要能把 zip 的 strict 触发）
        3. 每条候选**保留原来的字段**（text / source / score），再**加一个** `rerank_score`
        4. 按 `rerank_score` **从高到低**排序，取前 k
        5. 空候选 → 返回 []（不要让 scorer 被调用）

    提示（约 6 行）：
        if not candidates:
            return []
        pairs = make_pairs(query, candidates)
        scores = scorer(pairs)
        ranked = [
            {**c, "rerank_score": float(s)}
            for c, s in zip(candidates, scores, strict=True)
        ]
        return sorted(ranked, key=lambda x: x["rerank_score"], reverse=True)[:k]

    逐行解释：
        if not candidates: return []   ← 空输入早退（也避免白调 scorer）
        make_pairs(...)                 ← 拼 [[q, t], ...]（cross-encoder 的输入格式）
        scorer(pairs)                   ← 逐对打分（真实是 CrossEncoder.predict）
        {**c, "rerank_score": float(s)} ← 字典展开 + 覆盖：保留 text/source/score，新增一个字段
        zip(..., strict=True)           ← 分数个数和候选个数对不上就报错（别悄悄少算）
        sorted(..., reverse=True)[:k]   ← 排序取前 k

    坑：`{**c, "rerank_score": s}` 会新建字典，**不会改到原来的 candidates**——
    这是好事（调用方的数据不被污染）。
    """
    # TODO(你·A1): 约 6 行
    if not candidates:
        return[]
    pairs =make_pairs(query,candidates)
    scores= scorer(pairs)
    ranked=[
        {**c,"rerank_score":float(s)}
        for c,s in zip(candidates,scores,strict=True)
    ]
    return sorted(ranked,key=lambda x:x["rerank_score"],reverse=True)[:k]


# ======================================================================
# 真跑：粗召回 20 → 精排 5，并对比前后
# ======================================================================
def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="how to create a collection")
    parser.add_argument("--depth", default=RERANK_DEPTH, type=int)
    args = parser.parse_args()

    # ① 粗召回（昨天的 Chroma）
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import chromadb  # noqa: PLC0415
    from sentence_transformers import CrossEncoder, SentenceTransformer  # noqa: PLC0415
    from vectorstore import make_collection, search  # noqa: PLC0415

    client = chromadb.PersistentClient(path=str(ROOT / "data/index/chroma"))
    collection = make_collection(client)

    local_embed = ROOT / "data" / "models" / "bge-m3"
    embed = SentenceTransformer(str(local_embed))
    q = embed.encode([args.query], normalize_embeddings=True)[0]
    candidates = search(collection, q, k=args.depth)
    print(f"粗召回 {len(candidates)} 条（Chroma）")

    # ② 精排（cross-encoder）
    local_rerank = ROOT / "data" / "models" / "bge-reranker-v2-m3"
    reranker = CrossEncoder(str(local_rerank))
    ranked = rerank(reranker.predict, args.query, candidates, k=TOP_K)
    print(f"精排后取 {len(ranked)} 条\n")

    print("=== 精排后 top-5 ===")
    for i, h in enumerate(ranked, start=1):
        print(
            f"  [{i}] rerank={h['rerank_score']:+.3f}  (原向量 {h['score']:.3f})  "
            f"{h['source']}  {h['text'][:44]!r}"
        )

    print("\n=== 对比：原来 top-5 的第一条 vs 精排后的第一条 ===")
    print(f"  粗召回 top1: {candidates[0]['source']}")
    print(f"  精排    top1: {ranked[0]['source']}")
    return 0


# ======================================================================
# 自测题
#   1. bi-encoder（bge-m3）和 cross-encoder（reranker）的区别？
#   2. 为什么只 rerank 前 20 条，不全部 rerank？
#   3. rerank_score 是 logit，为什么排序不需要先 sigmoid？
# ======================================================================


if __name__ == "__main__":
    sys.exit(main())
