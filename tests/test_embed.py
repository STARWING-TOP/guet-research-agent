"""Day 13 的测试：全部离线，**不加载 bge-m3**（2.2GB，测试不该碰它）。

跑法：uv run pytest tests/test_embed.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from embed import (  # noqa: E402
    DIM,
    cosine_topk,
    encode_texts,
    load_chunks,
    load_index,
    save_index,
)


def fake_encoder(batch: list[str]) -> np.ndarray:
    """假编码器：按文本长度造确定性的向量（不用模型，秒级）。"""
    out = np.zeros((len(batch), DIM), dtype=np.float32)
    for i, text in enumerate(batch):
        out[i, 0] = len(text)
        out[i, 1] = len(text) % 7
    return out


# ======================================================================
# 【预习】三条现在就是绿的
# ======================================================================
def test_load_chunks_reads_jsonl(tmp_path: Path) -> None:
    p = tmp_path / "chunks.jsonl"
    lines = [
        {"source": "a.md", "index": 0, "text": "hello"},
        {"source": "b.md", "index": 1, "text": "world"},
    ]
    p.write_text("\n".join(json.dumps(r) for r in lines) + "\n", encoding="utf-8")
    got = load_chunks(p)
    assert len(got) == 2
    assert got[0]["text"] == "hello"


def test_save_and_load_index_roundtrip(tmp_path: Path) -> None:
    chunks = [{"source": "a.md", "text": "hello"}, {"source": "b.md", "text": "world"}]
    vectors = np.arange(8, dtype=np.float32).reshape(2, 4)
    out = tmp_path / "embeddings.npz"
    save_index(out, chunks, vectors)
    loaded = load_index(out)
    assert loaded["vectors"].shape == (2, 4)
    assert list(loaded["sources"]) == ["a.md", "b.md"]


def test_dim_constant_is_1024() -> None:
    assert DIM == 1024


# ======================================================================
# A 组：encode_texts
# ======================================================================
def test_encode_shape() -> None:
    vecs = encode_texts(fake_encoder, ["a", "bb", "ccc"])
    assert vecs.shape == (3, DIM)


def test_encode_dtype_float32() -> None:
    vecs = encode_texts(fake_encoder, ["a", "bb"])
    assert vecs.dtype == np.float32


def test_encode_preserves_order() -> None:
    vecs = encode_texts(fake_encoder, ["a", "bbbb"])
    assert vecs[0, 0] == 1.0  # 第一条长度 1
    assert vecs[1, 0] == 4.0  # 第二条长度 4


def test_encode_batches_correctly() -> None:
    """5 条文本、batch_size=2 → 应该调用 3 次（2+2+1）。"""
    calls: list[int] = []

    def spy(batch: list[str]) -> np.ndarray:
        calls.append(len(batch))
        return fake_encoder(batch)

    encode_texts(spy, ["a", "b", "c", "d", "e"], batch_size=2)
    assert calls == [2, 2, 1]


def test_encode_empty_input() -> None:
    vecs = encode_texts(fake_encoder, [])
    assert vecs.shape == (0, DIM)
    assert vecs.dtype == np.float32


def test_encode_batch_size_larger_than_input() -> None:
    vecs = encode_texts(fake_encoder, ["a", "b"], batch_size=100)
    assert vecs.shape == (2, DIM)


# ======================================================================
# B 组：cosine_topk
# ======================================================================
def test_topk_sorted_descending() -> None:
    matrix = np.array(
        [[1.0, 0.0], [0.0, 1.0], [0.7, 0.7]], dtype=np.float32
    )
    got = cosine_topk(np.array([1.0, 0.0], dtype=np.float32), matrix, k=3)
    scores = [s for _, s in got]
    assert scores == sorted(scores, reverse=True)


def test_topk_best_match_first() -> None:
    matrix = np.array([[1.0, 0.0], [0.0, 1.0], [0.9, 0.1]], dtype=np.float32)
    got = cosine_topk(np.array([1.0, 0.0], dtype=np.float32), matrix, k=2)
    assert got[0][0] == 0
    assert got[0][1] > 0.9


def test_topk_k_larger_than_matrix() -> None:
    matrix = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
    got = cosine_topk(np.array([1.0, 0.0], dtype=np.float32), matrix, k=10)
    assert len(got) == 2


def test_topk_identical_vector_score_one() -> None:
    vector = np.array([3.0, 4.0], dtype=np.float32)  # 未归一化也能算对
    got = cosine_topk(vector, vector.reshape(1, 2), k=1)
    assert got[0][1] == 1.0 or abs(got[0][1] - 1.0) < 1e-6


def test_topk_orthogonal_score_zero() -> None:
    matrix = np.array([[0.0, 1.0]], dtype=np.float32)
    got = cosine_topk(np.array([1.0, 0.0], dtype=np.float32), matrix, k=1)
    assert abs(got[0][1]) < 1e-6


def test_topk_opposite_is_negative() -> None:
    matrix = np.array([[-1.0, 0.0]], dtype=np.float32)
    got = cosine_topk(np.array([1.0, 0.0], dtype=np.float32), matrix, k=1)
    assert got[0][1] < -0.99


def test_topk_returns_python_types() -> None:
    """返回的 (int, float) 要能直接 json 序列化。"""
    matrix = np.array([[1.0, 0.0]], dtype=np.float32)
    got = cosine_topk(np.array([1.0, 0.0], dtype=np.float32), matrix, k=1)
    idx, score = got[0]
    assert isinstance(idx, int)
    assert isinstance(score, float)
    json.dumps({"idx": idx, "score": score})
