"""Day 16 的测试：评测指标（离线，不加载模型）

跑法：uv run --extra rag pytest tests/test_eval_retrieval.py -q
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from eval_retrieval import (  # noqa: E402
    QUESTIONS_PATH,
    evaluate,
    hit_at_k,
    load_questions,
    reciprocal_rank,
)


def _questions() -> list[dict]:
    return load_questions()


# ======================================================================
# 【预习】三条：评测集本身
# ======================================================================
def test_questions_file_exists() -> None:
    assert QUESTIONS_PATH.is_file()


def test_questions_has_20() -> None:
    assert len(_questions()) == 20


def test_each_question_has_required_fields() -> None:
    for q in _questions():
        assert q["id"] and isinstance(q["question"], str)
        assert isinstance(q["gold_sources"], list) and q["gold_sources"]
        assert all(isinstance(s, str) for s in q["gold_sources"])


# ======================================================================
# A1：hit_at_k
# ======================================================================
def test_hit_at_k_true() -> None:
    assert hit_at_k(["a.md", "b.md", "c.md"], ["b.md"], 3) is True


def test_hit_at_k_false() -> None:
    assert hit_at_k(["a.md", "b.md", "c.md"], ["z.md"], 3) is False


def test_hit_at_k_respects_k() -> None:
    # gold 在第 4 条，k=3 时不算命中
    assert hit_at_k(["a", "b", "c", "gold"], ["gold"], 3) is False
    assert hit_at_k(["a", "b", "c", "gold"], ["gold"], 4) is True


def test_hit_at_k_multiple_gold() -> None:
    assert hit_at_k(["a", "b"], ["x", "b"], 2) is True


def test_hit_at_k_empty_sources() -> None:
    assert hit_at_k([], ["a"], 5) is False


# ======================================================================
# A2：reciprocal_rank
# ======================================================================
def test_reciprocal_rank_first() -> None:
    assert reciprocal_rank(["gold", "b", "c"], ["gold"], 5) == 1.0


def test_reciprocal_rank_second() -> None:
    assert reciprocal_rank(["a", "gold", "c"], ["gold"], 5) == 0.5


def test_reciprocal_rank_third() -> None:
    assert abs(reciprocal_rank(["a", "b", "gold"], ["gold"], 5) - 1 / 3) < 1e-9


def test_reciprocal_rank_miss() -> None:
    assert reciprocal_rank(["a", "b", "c"], ["gold"], 5) == 0.0


def test_reciprocal_rank_respects_k() -> None:
    # gold 在 第 6 名，k=5 时视为没命中
    sources = ["a", "b", "c", "d", "e", "gold"]
    assert reciprocal_rank(sources, ["gold"], 5) == 0.0
    assert abs(reciprocal_rank(sources, ["gold"], 6) - 1 / 6) < 1e-9


def test_reciprocal_rank_uses_first_hit() -> None:
    assert reciprocal_rank(["a", "gold", "gold"], ["gold"], 5) == 0.5


# ======================================================================
# evaluate（已写好，也测一下）
# ======================================================================
def test_evaluate_empty() -> None:
    assert evaluate([], k=5) == {"n": 0, "recall@k": 0.0, "mrr@k": 0.0}


def test_evaluate_simple() -> None:
    rows = [
        {"sources": ["a", "gold"], "gold_sources": ["gold"]},  # 第 2 名命中
        {"sources": ["a", "b", "c"], "gold_sources": ["gold"]},  # 没中
    ]
    r = evaluate(rows, k=5)
    assert r["n"] == 2
    assert r["recall@k"] == 0.5
    assert abs(r["mrr@k"] - 0.25) < 1e-9  # (0.5 + 0) / 2
