"""检索层：把 W4 学过的三步（embed → Chroma → rerank）包成一个函数。

`scripts/` 里的 `embed.py` / `vectorstore.py` / `rerank.py` 是"学的时候"写的脚本；
这里把它们串起来，给 agent 的工具层调用。

两个要点：
    1. **延迟导入** —— 只有在真正调用 `search()` 时才 import chromadb / sentence-transformers。
       否则 `import agent.rag` 就会加载 2 GB 模型，测试会变得很慢。
    2. 流程：bge-m3 编码问题 → Chroma 取 20 条 → bge-reranker 精排 → 取前 k 条。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
INDEX_DIR = ROOT / "data" / "index" / "chroma"
EMBED_MODEL_DIR = ROOT / "data" / "models" / "bge-m3"
RERANK_MODEL_DIR = ROOT / "data" / "models" / "bge-reranker-v2-m3"
COLLECTION_NAME = "chroma-docs"
COARSE_K = 20

_STATE: dict[str, Any] = {"collection": None, "embedder": None, "reranker": None}


def _load() -> dict[str, Any]:
    """第一次调用时加载 Chroma 集合 + 两个模型（约 20 秒，只加载一次）。"""
    if _STATE["collection"] is None:
        import chromadb
        from sentence_transformers import CrossEncoder, SentenceTransformer

        client = chromadb.PersistentClient(path=str(INDEX_DIR))
        _STATE["collection"] = client.get_or_create_collection(
            name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
        )
        _STATE["embedder"] = SentenceTransformer(str(EMBED_MODEL_DIR))
        _STATE["reranker"] = CrossEncoder(str(RERANK_MODEL_DIR))
    return _STATE


def search(query: str, k: int = 5) -> list[dict[str, Any]]:
    """检索并返回前 k 条（按 rerank 分数从高到低）。

    每条形如：{"source": "mintlify/...", "text": "...", "score": 0.69, "rerank_score": 0.97}
    `score` 是向量相似度，`rerank_score` 是精排分。
    """
    state = _load()
    q = state["embedder"].encode([query], normalize_embeddings=True)[0]
    result = state["collection"].query(
        query_embeddings=[list(map(float, q))], n_results=COARSE_K
    )
    docs = result["documents"][0]
    metas = result["metadatas"][0]
    dists = result["distances"][0]
    rerank_scores = state["reranker"].predict([[query, d] for d in docs])

    hits = [
        {
            "source": m["source"],
            "text": d,
            "score": 1.0 - float(dist),
            "rerank_score": float(s),
        }
        for d, m, dist, s in zip(docs, metas, dists, rerank_scores, strict=True)
    ]
    hits.sort(key=lambda h: h["rerank_score"], reverse=True)
    return hits[:k]
