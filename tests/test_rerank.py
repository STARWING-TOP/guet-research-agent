"""Day 15 的测试：rerank（**用假 scorer，不加载 reranker 模型**）

跑法：uv run --extra rag pytest tests/test_rerank.py -q
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from rerank import (  # noqa: E402
    RERANK_DEPTH,
    RERANKER_MODEL,
    TOP_K,
    make_pairs,
    rerank,
    sigmoid,
)


def candidates() -> list[dict[str, Any]]:
    return [
        {"text": "创建集合", "source": "a.md", "score": 0.61},
        {"text": "删除集合", "source": "b.md", "score": 0.60},
        {"text": "天气不错", "source": "c.md", "score": 0.59},
    ]


def fixed_scorer(scores: list[float]):
    """假 scorer：不管输入，直接返回给定分数。"""

    def _score(pairs: list[list[str]]) -> np.ndarray:
        return np.asarray(scores, dtype=np.float32)

    return _score


# ======================================================================
# 【预习】三条现在就是绿的
# ======================================================================
def test_make_pairs_shape() -> None:
    cands = candidates()
    pairs = make_pairs("问题", cands)
    assert pairs == [
        ["问题", "创建集合"],
        ["问题", "删除集合"],
        ["问题", "天气不错"],
    ]


def test_constants() -> None:
    assert RERANK_DEPTH > TOP_K > 0
    assert RERANKER_MODEL.startswith("BAAI/")


def test_sigmoid_maps_to_zero_one() -> None:
    out = sigmoid([-100.0, 0.0, 100.0])
    assert 0.0 <= out[0] < 0.5 < out[2] <= 1.0
    assert abs(out[1] - 0.5) < 1e-9


# ======================================================================
# A 组：rerank
# ======================================================================
def test_rerank_returns_k() -> None:
    got = rerank(fixed_scorer([0.1, 0.9, 0.5]), "q", candidates(), k=2)
    assert len(got) == 2


def test_rerank_sorted_by_rerank_score_desc() -> None:
    got = rerank(fixed_scorer([0.1, 0.9, 0.5]), "q", candidates(), k=3)
    scores = [g["rerank_score"] for g in got]
    assert scores == sorted(scores, reverse=True)
    assert got[0]["text"] == "删除集合"  # 0.9 最高的那条


def test_rerank_keeps_original_fields() -> None:
    got = rerank(fixed_scorer([0.1, 0.9, 0.5]), "q", candidates(), k=3)
    for g in got:
        assert set(g) == {"text", "source", "score", "rerank_score"}


def test_rerank_score_is_float() -> None:
    got = rerank(fixed_scorer([0.1, 0.9, 0.5]), "q", candidates(), k=1)
    assert isinstance(got[0]["rerank_score"], float)


def test_rerank_k_larger_than_candidates() -> None:
    got = rerank(fixed_scorer([0.1, 0.9, 0.5]), "q", candidates(), k=10)
    assert len(got) == 3


def test_rerank_empty_candidates_returns_empty() -> None:
    called: list[int] = []

    def spy(pairs: list[list[str]]) -> list[float]:
        called.append(len(pairs))
        return []

    assert rerank(spy, "q", [], k=3) == []
    assert called == [], "空候选不该调用 scorer"


def test_rerank_passes_pairs_to_scorer() -> None:
    seen: list[list[list[str]]] = []

    def spy(pairs: list[list[str]]) -> list[float]:
        seen.append(pairs)
        return [0.5] * len(pairs)

    rerank(spy, "怎么创建", candidates(), k=3)
    assert seen[0][0] == ["怎么创建", "创建集合"]
    assert len(seen[0]) == 3


def test_rerank_does_not_mutate_input() -> None:
    cands = candidates()
    before = [dict(c) for c in cands]
    rerank(fixed_scorer([0.1, 0.9, 0.5]), "q", cands, k=3)
    assert cands == before, "不应该改调用方的候选列表"
    assert all("rerank_score" not in c for c in cands)


def test_rerank_score_count_mismatch_raises() -> None:
    # 分数只给 2 个，但候选有 3 条 → strict zip 应报 ValueError
    import pytest

    with pytest.raises(ValueError):
        rerank(fixed_scorer([0.1, 0.9]), "q", candidates(), k=3)
