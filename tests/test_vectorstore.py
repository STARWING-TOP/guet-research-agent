"""Day 14 的测试：Chroma 建库 + 检索（**内存库，离线秒跑**）

跑法：uv run --extra rag pytest tests/test_vectorstore.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import chromadb
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from vectorstore import (  # noqa: E402
    COLLECTION_NAME,
    index_chunks,
    load_inputs,
    make_collection,
    search,
)


def fresh_collection() -> Any:
    """每个测试一个全新的内存库（EphemeralClient 用内存，不写盘）。"""
    client = chromadb.EphemeralClient()
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    return make_collection(client)


def tiny_inputs() -> tuple[list[dict[str, Any]], np.ndarray]:
    """3 条小语料 + 3 个 2 维向量（方便手算相似度）。"""
    chunks = [
        {"source": "a.md", "index": 0, "text": "创建集合"},
        {"source": "a.md", "index": 1, "text": "删除集合"},
        {"source": "b.md", "index": 0, "text": "天气不错"},
    ]
    vectors = np.array(
        [[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]], dtype=np.float32
    )
    return chunks, vectors


# ======================================================================
# 【预习】三条现在就是绿的
# ======================================================================
def test_make_collection_creates_empty_collection() -> None:
    col = fresh_collection()
    assert col.count() == 0


def test_collection_name_is_valid() -> None:
    assert 3 <= len(COLLECTION_NAME) <= 512


def test_load_inputs_roundtrip(tmp_path: Path) -> None:
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        "\n".join(json.dumps(c) for c in [{"source": "a.md", "index": 0, "text": "hi"}]),
        encoding="utf-8",
    )
    vec_path = tmp_path / "v.npz"
    np.savez(vec_path, vectors=np.array([[1.0, 2.0]], dtype=np.float32))
    chunks, vectors = load_inputs(chunks_path, vec_path)
    assert len(chunks) == 1
    assert vectors.shape == (1, 2)


# ======================================================================
# A 组：index_chunks
# ======================================================================
def test_index_returns_count() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    assert index_chunks(col, chunks, vectors) == 3


def test_index_count_matches() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    assert col.count() == 3


def test_index_ids_are_unique_and_contain_source() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    got = col.get()
    ids = set(got["ids"])
    assert len(ids) == 3
    assert any("a.md#0" in i for i in ids)


def test_index_stores_source_metadata() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    metas = [m for m in col.get()["metadatas"]]
    assert {m["source"] for m in metas} == {"a.md", "b.md"}


def test_index_stores_documents() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    docs = set(col.get()["documents"])
    assert "创建集合" in docs


def test_index_length_mismatch_raises() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    with pytest.raises(ValueError):
        index_chunks(col, chunks[:2], vectors)


# ======================================================================
# B 组：search
# ======================================================================
def test_search_returns_k_items() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    hits = search(col, np.array([1.0, 0.0], dtype=np.float32), k=2)
    assert len(hits) == 2


def test_search_shape_has_text_source_score() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    hits = search(col, np.array([1.0, 0.0], dtype=np.float32), k=1)
    assert set(hits[0]) == {"text", "source", "score"}


def test_search_best_match_first() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    hits = search(col, np.array([1.0, 0.0], dtype=np.float32), k=3)
    assert hits[0]["text"] == "创建集合"


def test_search_scores_descending() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    hits = search(col, np.array([0.6, 0.8], dtype=np.float32), k=3)
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)


def test_search_score_is_similarity_not_distance() -> None:
    """查询向量正好等于第一条 → 相似度应该接近 1（不是 0）。"""
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    hits = search(col, np.array([1.0, 0.0], dtype=np.float32), k=1)
    assert hits[0]["score"] > 0.99


def test_search_empty_collection_returns_empty() -> None:
    col = fresh_collection()
    hits = search(col, np.array([1.0, 0.0], dtype=np.float32), k=3)
    assert hits == []


def test_search_k_larger_than_count() -> None:
    col = fresh_collection()
    chunks, vectors = tiny_inputs()
    index_chunks(col, chunks, vectors)
    hits = search(col, np.array([1.0, 0.0], dtype=np.float32), k=10)
    assert len(hits) == 3
