"""Day 5 练习的测试。跑法：uv run pytest tests/test_iters.py -q

从上往下做：A 组（推导式/排序）→ B 组（生成器）→ C 组（去重/多级排序）。
最前面 3 条【预习】现在就是绿的，先跑一遍看懂它们——尤其第 2 条，那是今天自测题第 3 题的答案。
"""

from __future__ import annotations

import inspect
import sys
from itertools import islice
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from iters import (  # noqa: E402
    first_overlong,
    iter_chunks,
    read_lines,
    sort_chunks,
    take,
    top_words,
    unique_sources,
)
from oop import Chunk  # noqa: E402

# ======================================================================
# 【预习】三条现在就是绿的，不是你的 TODO
# ======================================================================


def test_generator_can_only_be_iterated_once() -> None:
    """今天的坑 #1：生成器只能迭代一次，第二次是空的，而且不报错。"""
    g = (x * 2 for x in range(3))
    assert list(g) == [0, 2, 4]
    assert list(g) == []  # 不报错，静默返回空 —— 这就是它难查的原因


def test_generator_expression_is_lazy() -> None:
    """生成器表达式不会立刻计算：只有被消费时才逐个产出。"""
    pulled: list[int] = []
    g = (pulled.append(x) or x for x in range(100))
    assert pulled == []  # 还没消费，一个都没算
    assert list(islice(g, 3)) == [0, 1, 2]
    assert pulled == [0, 1, 2]  # 只算了 3 个，剩下 97 个没动


def test_minus_key_vs_reverse_differ_on_multi_level() -> None:
    """今天自测题 #3 的答案：-x 只翻一层，reverse=True 把所有层都翻。"""
    rows = [("guet.md", 10), ("guet.md", 30), ("a.md", 5)]

    by_minus = sorted(rows, key=lambda r: (r[0], -r[1]))
    assert by_minus == [("a.md", 5), ("guet.md", 30), ("guet.md", 10)]

    by_reverse = sorted(rows, key=lambda r: (r[0], r[1]), reverse=True)
    assert by_reverse == [("guet.md", 30), ("guet.md", 10), ("a.md", 5)]  # source 也降序了


# ======================================================================
# A 组：推导式 + 内置聚合
# ======================================================================
def test_top_words_basic() -> None:
    assert top_words("b b b a a c", 1) == [("b", 3)]


def test_top_words_tie_breaks_by_word() -> None:
    # a、b 都是 2 次 → 按字母序 a 在前
    assert top_words("b a b c a", 2) == [("a", 2), ("b", 2)]


def test_top_words_k_larger_than_unique() -> None:
    assert top_words("b a", 5) == [("a", 1), ("b", 1)]


def test_top_words_empty() -> None:
    assert top_words("", 3) == []


def test_top_words_splits_on_whitespace() -> None:
    assert top_words("x\tx\ny", 1) == [("x", 2)]  # 制表符/换行也算分隔


def test_first_overlong_found() -> None:
    assert first_overlong(["abc", "de", "fghij"], 3) == 3


def test_first_overlong_none_when_all_ok() -> None:
    assert first_overlong(["ab", "cd"], 5) is None
    assert first_overlong([], 10) is None


def test_first_overlong_counts_from_one() -> None:
    assert first_overlong(["x" * 10, "ok"], 3) == 1  # 第 1 行，不是第 0 行


# ======================================================================
# B 组：生成器
# ======================================================================


def _write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "sample.txt"
    p.write_text(body, encoding="utf-8")
    return p


def test_read_lines_basic(tmp_path: Path) -> None:
    p = _write(tmp_path, "a\nb\nc\n")
    assert list(read_lines(p)) == ["a", "b", "c"]


def test_read_lines_skips_blank_lines(tmp_path: Path) -> None:
    p = _write(tmp_path, "a\n\n  \nb\n")
    assert list(read_lines(p)) == ["a", "b"]


def test_read_lines_keeps_trailing_spaces(tmp_path: Path) -> None:
    # 去掉换行但保留行尾空格 —— 用 strip() 就会把空格吃掉，这条会红
    p = _write(tmp_path, "abc  \nxy\n")
    assert list(read_lines(p)) == ["abc  ", "xy"]


def test_read_lines_is_a_generator(tmp_path: Path) -> None:
    p = _write(tmp_path, "a\n")
    obj = read_lines(p)
    assert inspect.isgenerator(obj), "必须用 yield 写，不能 return 一个 list"
    assert list(obj) == ["a"]


def test_read_lines_is_lazy(tmp_path: Path) -> None:
    """调用时不读文件：删了文件再迭代，才会炸。证明它确实是惰性的。"""
    p = _write(tmp_path, "a\nb\n")
    gen = read_lines(p)
    p.unlink()
    with pytest.raises(FileNotFoundError):
        list(gen)  # 第一次 next() 才去打开文件


def test_iter_chunks_matches_chunk_text(tmp_path: Path) -> None:
    from chunk import chunk_text

    for text, size, overlap in [
        ("abcdefghij", 4, 1),
        ("abcdefgh", 4, 0),
        ("abcdefg", 4, 0),
        ("", 4, 0),
        ("中文内容测试一下分块", 3, 1),
    ]:
        assert list(iter_chunks(text, size, overlap)) == chunk_text(text, size, overlap)


def test_iter_chunks_is_a_generator() -> None:
    obj = iter_chunks("abcdef", 3, 0)
    assert inspect.isgenerator(obj), "必须用 yield 写，不能返回 list"


def test_iter_chunks_never_exceeds_size() -> None:
    for c in iter_chunks("abcdefghijklmnop", 5, 2):
        assert 0 < len(c) <= 5


def test_iter_chunks_invalid_size() -> None:
    with pytest.raises(ValueError):
        list(iter_chunks("abc", 0, 0))


def test_iter_chunks_invalid_overlap() -> None:
    with pytest.raises(ValueError):
        list(iter_chunks("abc", 4, 4))
    with pytest.raises(ValueError):
        list(iter_chunks("abc", 4, -1))


def test_take_basic() -> None:
    assert take([1, 2, 3, 4], 2) == [1, 2]
    assert take([1], 5) == [1]


def test_take_is_lazy() -> None:
    """关键测试：take 只能拉动 n 次，不能把生成器跑完。"""
    pulled: list[int] = []

    def counting(n: int):
        for i in range(n):
            pulled.append(i)
            yield i

    assert take(counting(1000), 3) == [0, 1, 2]
    assert pulled == [0, 1, 2], "只该拉动 3 次；用 list(items)[:n] 会把 1000 个全算完"


# ======================================================================
# C 组：排序与去重
# ======================================================================
def _chunk(text: str, source: str) -> Chunk:
    return Chunk(text, source, 0, len(text))


def test_unique_sources_keeps_first_seen_order() -> None:
    chunks = [_chunk("bbb", "b.md"), _chunk("a", "a.md"), _chunk("cc", "b.md")]
    assert unique_sources(chunks) == ["b.md", "a.md"]


def test_unique_sources_returns_list_not_set() -> None:
    chunks = [_chunk("a", "x.md")]
    assert isinstance(unique_sources(chunks), list), "要 list（有序），不是 set"


def test_unique_sources_empty() -> None:
    assert unique_sources([]) == []


def test_sort_chunks_multi_level() -> None:
    chunks = [_chunk("x" * 10, "guet.md"), _chunk("x" * 5, "a.md"), _chunk("x" * 30, "guet.md")]
    got = [(c.source, c.len) for c in sort_chunks(chunks)]
    assert got == [("a.md", 5), ("guet.md", 30), ("guet.md", 10)]


def test_sort_chunks_does_not_mutate_input() -> None:
    chunks = [_chunk("x" * 10, "b.md"), _chunk("x", "a.md")]
    before = list(chunks)
    sort_chunks(chunks)
    assert chunks == before, "sorted 返回新列表，原列表顺序不该变"
