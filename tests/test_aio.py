"""Day 8 练习的测试。跑法：uv run pytest tests/test_aio.py -q

注意：这些测试是**同步函数**，内部用 `asyncio.run(...)` 跑协程 —— 所以不需要
pytest-asyncio 插件，pytest 自己就能收集执行。

耗时类断言给了足够宽的容差（机器慢也不会误报），只验证"并发确实比串行快"这个量级。
"""

from __future__ import annotations

import asyncio
import inspect
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from aio import (  # noqa: E402
    fake_fetch,
    fetch_as_tasks,
    fetch_concurrent,
    fetch_sequential,
    fetch_with_timeout,
)

THREE = [("a", 0.1), ("b", 0.1), ("c", 0.1)]

# ======================================================================
# 【预习】五条现在就是绿的：协程本身的行为
# ======================================================================


def test_calling_async_function_returns_coroutine() -> None:
    """调用 async def 不会执行函数体，只造出一个协程对象。"""
    coro = fake_fetch("x", 0.01)
    assert inspect.iscoroutine(coro)
    coro.close()  # 不 close 会有 "never awaited" 警告


def test_fake_fetch_returns_expected_string() -> None:
    assert asyncio.run(fake_fetch("x", 0.01)) == "x:ok"


def test_asyncio_run_can_be_called_many_times() -> None:
    """每次 asyncio.run 都新建一个事件循环，所以测试里可以反复调用。"""
    assert asyncio.run(fake_fetch("a", 0.01)) == "a:ok"
    assert asyncio.run(fake_fetch("b", 0.01)) == "b:ok"


def test_gather_preserves_input_order() -> None:
    """gather 的顺序 = 传入顺序，不是完成顺序（后面 b 最快完成也排在第二位）。"""

    async def demo() -> list[str]:
        return list(await asyncio.gather(fake_fetch("a", 0.1), fake_fetch("b", 0.01)))

    assert asyncio.run(demo()) == ["a:ok", "b:ok"]


def test_timeout_error_is_builtin() -> None:
    """Python 3.11+ 的 wait_for 抛的是内置 TimeoutError（不是 asyncio.TimeoutError）。"""

    async def demo() -> None:
        await asyncio.wait_for(asyncio.sleep(0.2), timeout=0.01)

    with pytest.raises(TimeoutError):
        asyncio.run(demo())


# ======================================================================
# A 组：顺序 vs 并发
# ======================================================================
def test_sequential_returns_all_results() -> None:
    assert asyncio.run(fetch_sequential(THREE)) == ["a:ok", "b:ok", "c:ok"]


def test_sequential_preserves_order() -> None:
    tasks = [("c", 0.01), ("a", 0.05), ("b", 0.02)]
    assert asyncio.run(fetch_sequential(tasks)) == ["c:ok", "a:ok", "b:ok"]


def test_sequential_empty() -> None:
    assert asyncio.run(fetch_sequential([])) == []


def test_sequential_is_actually_serial() -> None:
    """三个 0.1s 的任务，顺序执行总耗时应该 ≥ 0.3s（容差放宽到 0.25s）。"""
    t0 = time.perf_counter()
    asyncio.run(fetch_sequential(THREE))
    assert time.perf_counter() - t0 >= 0.25, "顺序 await 的耗时应该是三个相加"


def test_concurrent_returns_all_results() -> None:
    assert asyncio.run(fetch_concurrent(THREE)) == ["a:ok", "b:ok", "c:ok"]


def test_concurrent_preserves_order() -> None:
    tasks = [("c", 0.01), ("a", 0.05), ("b", 0.02)]
    assert asyncio.run(fetch_concurrent(tasks)) == ["c:ok", "a:ok", "b:ok"]


def test_concurrent_empty() -> None:
    assert asyncio.run(fetch_concurrent([])) == []


def test_concurrent_is_actually_concurrent() -> None:
    """三个 0.1s 的任务，并发总耗时应该 ≈ 0.1s（容差放宽到 0.28s）。"""
    t0 = time.perf_counter()
    asyncio.run(fetch_concurrent(THREE))
    assert time.perf_counter() - t0 < 0.28, "并发应该只等最慢的那个"


def test_concurrent_faster_than_sequential() -> None:
    """最能说明问题的一条：并发必须明显快于顺序。"""
    t0 = time.perf_counter()
    asyncio.run(fetch_sequential(THREE))
    seq = time.perf_counter() - t0

    t0 = time.perf_counter()
    asyncio.run(fetch_concurrent(THREE))
    con = time.perf_counter() - t0

    assert con < seq * 0.7, f"并发 {con:.2f}s 没有比顺序 {seq:.2f}s 明显快"


# ======================================================================
# B 组：超时 + create_task
# ======================================================================
def test_timeout_fast_returns_value() -> None:
    assert asyncio.run(fetch_with_timeout("a", 0.01, 0.3)) == "a:ok"


def test_timeout_slow_raises() -> None:
    with pytest.raises(TimeoutError):
        asyncio.run(fetch_with_timeout("a", 0.4, 0.05))


def test_timeout_boundary_does_not_raise_for_fast_task() -> None:
    """边界：timeout 比 delay 大一点点，应该正常返回。"""
    assert asyncio.run(fetch_with_timeout("a", 0.01, 0.5)) == "a:ok"


def test_tasks_returns_all_results_in_order() -> None:
    assert asyncio.run(fetch_as_tasks(THREE)) == ["a:ok", "b:ok", "c:ok"]


def test_tasks_empty() -> None:
    assert asyncio.run(fetch_as_tasks([])) == []


def test_tasks_is_concurrent() -> None:
    t0 = time.perf_counter()
    asyncio.run(fetch_as_tasks(THREE))
    assert time.perf_counter() - t0 < 0.28, "create_task 也应该是并发"
