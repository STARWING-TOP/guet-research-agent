"""Day 16 练习：评测检索 —— 召回率@5 + MRR@5（M3 的数字）

跑法：
    uv run --extra rag pytest tests/test_eval_retrieval.py -q   # 离线，秒级
    uv run --extra rag pytest -q                                # 全量：写完应该是 293 passed
    uv run --extra rag python scripts/eval_retrieval.py          # 真跑（加载模型）

20 条问题在 `eval/questions.jsonl`，每条带：
    question        —— 问什么
    gold_sources    —— 答案所在的文件（可以有多个）
    lang / note     —— 语言、备注（zh 的 2 条用来测跨语言）

两个指标：
    recall@k = 有多少比例的问题，top-k 里**至少有一条来自 gold 文件**
    MRR@k    = 第一个命中排第几的倒数，取平均（第 1 名 1.0，第 2 名 0.5，没中 0）

2 个 TODO（各 2~5 行）：
    hit_at_k(sources, gold_sources, k)
    reciprocal_rank(sources, gold_sources, k)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS_PATH = ROOT / "eval" / "questions.jsonl"
RESULTS_PATH = ROOT / "eval" / "results.json"


def load_questions(path: Path = QUESTIONS_PATH) -> list[dict[str, Any]]:
    """读 eval/questions.jsonl（每行一个 JSON）。"""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


# ======================================================================
# A 组：两个指标
# ======================================================================
def hit_at_k(sources: list[str], gold_sources: list[str], k: int) -> bool:
    """top-k 的 sources 里，有没有任何一条属于 gold_sources。

    提示（1 行）：
        return any(s in set(gold_sources) for s in sources[:k])

    解释：
        sources[:k]       取前 k 条（切片越界不报错）
        s in set(gold)    所属判断（先用 set 转一下，O(1)）
        any(...)          有任意一条为真就返回 True
    """
    # TODO(你·A1): 1 行
    return any(s in set(gold_sources)for s in sources[:k])



def reciprocal_rank(sources: list[str], gold_sources: list[str], k: int = 5) -> float:
    """第一个 gold 排第几的倒数；top-k 里没有就返回 0.0。

    例：
        sources = [a, b, gold, c, d]  →  第 3 名命中  →  1/3 ≈ 0.333
        sources = [a, b, c, d, e]     →  没命中        →  0.0

    提示（约 5 行）：
        gold = set(gold_sources)
        for rank, source in enumerate(sources[:k], start=1):
            if source in gold:
                return 1.0 / rank
        return 0.0

    解释：
        enumerate(..., start=1)  让下标从 1 开始（"第 1 名"的 rank 是 1，不是 0）
        1.0 / rank               排名越靠前分越高
        循环结束了还没 return    说明没命中 → 0.0
    """
    # TODO(你·A2): 约 5 行
    gold=set(gold_sources)
    for rank ,source in enumerate(sources[:k],start=1):
        if source in gold:
            return 1.0/rank
    return 0.0
   


# ======================================================================
# 已写好：把每个问题的得分汇总成两个指标
# ======================================================================
def evaluate(rows: list[dict[str, Any]], k: int = 5) -> dict[str, Any]:
    """rows: [{"sources": [...], "gold_sources": [...]}, ...]"""
    n = len(rows)
    if n == 0:
        return {"n": 0, "recall@k": 0.0, "mrr@k": 0.0}
    hits = sum(1 for r in rows if hit_at_k(r["sources"], r["gold_sources"], k))
    rr = sum(reciprocal_rank(r["sources"], r["gold_sources"], k) for r in rows)
    return {"n": n, "recall@k": hits / n, "mrr@k": rr / n}


# ======================================================================
# 真跑：加载模型 → 检索 → 算指标
# ======================================================================
def run_eval() -> dict[str, Any]:
    """对 20 条问题跑：① 粗召回 top-20 ② 精排 top-5 ③ 算指标。"""
    import chromadb
    from sentence_transformers import CrossEncoder, SentenceTransformer

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rerank import TOP_K, rerank
    from vectorstore import make_collection, search

    questions = load_questions()
    print(f"评测集：{len(questions)} 条问题")

    client = chromadb.PersistentClient(path=str(ROOT / "data/index/chroma"))
    collection = make_collection(client)
    if collection.count() == 0:
        print("Chroma 库是空的，先跑 scripts/vectorstore.py")
        return {}

    embedder = SentenceTransformer(str(ROOT / "data/models/bge-m3"))
    reranker = CrossEncoder(str(ROOT / "data/models/bge-reranker-v2-m3"))

    rows: list[dict[str, Any]] = []
    for q in questions:
        vec = embedder.encode([q["question"]], normalize_embeddings=True)[0]
        coarse = search(collection, vec, k=20)
        ranked = rerank(reranker.predict, q["question"], coarse, k=TOP_K)
        rows.append(
            {
                "id": q["id"],
                "question": q["question"],
                "lang": q.get("lang", "en"),
                "gold_sources": q["gold_sources"],
                "coarse_sources": [h["source"] for h in coarse],      # top-20
                "rerank_sources": [h["source"] for h in ranked],      # top-5
            }
        )

    def rows_with(key: str) -> list[dict[str, Any]]:
        return [{"sources": r[key], "gold_sources": r["gold_sources"]} for r in rows]

    # 三个口径：粗召回 top-20（上限）/ 粗召回 top-5 / 精排 top-5
    coarse20 = evaluate(rows_with("coarse_sources"), k=20)
    coarse5 = evaluate(rows_with("coarse_sources"), k=5)
    rerank5 = evaluate(rows_with("rerank_sources"), k=5)

    print("\n=== 逐题（粗召回 top5 → 精排 top5）===")
    for r in rows:
        bc = hit_at_k(r["coarse_sources"], r["gold_sources"], 5)
        ba = hit_at_k(r["rerank_sources"], r["gold_sources"], 5)
        mark_c = "✓" if bc else "✗"
        mark_a = "✓" if ba else "✗"
        print(f"  {r['id']}  {r['question'][:52]:<52}  粗{mark_c} 精{mark_a}  [{r['lang']}]")

    print("\n=== 汇总（M3 的数字）===")
    print(f"  粗召回 top-20  recall={coarse20['recall@k']:.1%}")
    print(f"  粗召回 top-5   recall={coarse5['recall@k']:.1%}  MRR={coarse5['mrr@k']:.3f}")
    print(f"  精排   top-5   recall={rerank5['recall@k']:.1%}  MRR={rerank5['mrr@k']:.3f}")

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(
        json.dumps(
            {"coarse20": coarse20, "coarse5": coarse5, "rerank5": rerank5, "rows": rows},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n结果已写入 {RESULTS_PATH}")
    return {"coarse20": coarse20, "coarse5": coarse5, "rerank5": rerank5}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quiet", action="store_true")
    _ = parser.parse_args()
    run_eval()
    return 0


# ======================================================================
# 自测题
#   1. recall@k 和 MRR@k 有什么区别？各自适合什么场景？
#   2. 为什么粗召回 top-20 的 recall 是"上限"？
#   3. 如果 rerank 后 recall 下降了，可能是什么原因？
# ======================================================================


if __name__ == "__main__":
    sys.exit(main())
