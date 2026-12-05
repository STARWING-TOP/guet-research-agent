"""Day 8 练习：asyncio 基础（协程 / await / gather / create_task / 超时）。

跑法：
    uv run pytest tests/test_aio.py -q     # 只跑今天这 20 条
    uv run pytest -q                       # 全量：写完应该是 168 passed
    uv run python scripts/aio.py           # demo：看顺序 vs 并发的耗时差

为什么今天只学这些：
    W3 的 ReAct 循环要并发调工具、W6 的流式 Web 要 async 端点、调用 DeepSeek 用 httpx.AsyncClient。
    今天砍掉了「并发限制（Semaphore）/ 取消（CancelledError）/ 异常传播细节」——W6 撞到再补。

4 个 TODO：

    起点（骨架原样，5 条测试自带就绿）                      148 → 153
    A 组 顺序 vs 并发（这是今天唯一要"理解"的事）            153 → 162
    B 组 超时 + create_task                                  162 → 168

C++ 对照：
    没有协程（C++20 有但极难用）   → async/await 一行一个
    std::future / std::async        → asyncio.create_task
    手动线程池 + 条件变量            → 根本不用，单线程事件循环搞定
    回调地狱                         → await 按顺序写，像同步代码

三条重点：
    1. **`async def` 不会自动并发**。写顺序 `await`，照样是一个等完再等下一个（耗时相加）。
       只有 `gather` / `create_task` 才能让它们"同时等"。
    2. **`await asyncio.sleep(n)` 才会让出控制权**；`time.sleep(n)` 会把整个事件循环卡死。
    3. **`gather` 返回的顺序 = 传入顺序**，不是完成顺序（这点和 Promise.race 不同）。
"""

from __future__ import annotations

import asyncio
import time


# ======================================================================
# 已写好：模拟一次网络请求（不要改）
# ======================================================================
async def fake_fetch(name: str, delay: float = 0.1) -> str:
    """等 delay 秒，返回 'name:ok'。用它代替真实网络请求，测试才跑得快、不花钱。"""
    await asyncio.sleep(delay)
    return f"{name}:ok"


# ======================================================================
# A 组：顺序 vs 并发
# ======================================================================
async def fetch_sequential(tasks: list[tuple[str, float]]) -> list[str]:
    """**一个等完再等下一个**，返回结果列表（保持传入顺序）。

    例：
        tasks = [("a", 0.1), ("b", 0.1), ("c", 0.1)]
        fetch_sequential(tasks) 大约耗时 0.30s

    提示（3 行）：
        results: list[str] = []
        for name, delay in tasks:
            results.append(await fake_fetch(name, delay))
        return results

    注意 `await` 写在 append 里面：**每个 await 都会等完才继续**，所以是串行。
    """
    # TODO(你·A1): 3 行
    results: list[str]=[]
    for name,delay in tasks:
         results.append(await fake_fetch(name,delay))
    return results

async def fetch_concurrent(tasks: list[tuple[str, float]]) -> list[str]:
    """**同时等**，返回结果列表（保持传入顺序）。

    例：
        tasks = [("a", 0.1), ("b", 0.1), ("c", 0.1)]
        fetch_concurrent(tasks) 大约耗时 0.10s

    提示（2 行）：
        coros = [fake_fetch(name, delay) for name, delay in tasks]
        return list(await asyncio.gather(*coros))

    关键点：
        * `asyncio.gather(*coros)` 把多个协程**一次性挂到事件循环上**，然后一起等。
        * `*coros` 是解包 —— gather 要的是一个个协程，不是一个 list。
        * `list(...)` 因为 gather 返回的是它自己的结果对象（可迭代，不是 list）。
    """
    # TODO(你·A2): 2 行
    coros=[fake_fetch(name,delay)for name ,delay in tasks]
    return list(await asyncio.gather(*coros))



# ======================================================================
# B 组：超时 + create_task
# ======================================================================
async def fetch_with_timeout(name: str, delay: float, timeout: float) -> str:
    """带超时地取一次：超过 timeout 秒就抛 TimeoutError，否则返回结果。

    例：
        await fetch_with_timeout("a", 0.05, 0.3)  -> "a:ok"
        await fetch_with_timeout("a", 0.5, 0.1)   -> 抛 TimeoutError

    提示（1 行）：
        return await asyncio.wait_for(fake_fetch(name, delay), timeout=timeout)

    `asyncio.wait_for(协程, timeout=秒)`：超时就取消那个协程并抛 `TimeoutError`
    （Python 3.11+ 就是内置的 `TimeoutError`，不用写 `asyncio.TimeoutError`）。
    """
    # TODO(你·B1): 1 行
    return await asyncio.wait_for(fake_fetch(name,delay),timeout=timeout)


async def fetch_as_tasks(tasks: list[tuple[str, float]]) -> list[str]:
    """用 `create_task` 先启动全部，再统一收结果（保持传入顺序）。

    什么时候用它而不是 gather：需要**中途操作**任务时（取消、加超时、查状态、
    或者启动一批之后再决定要不要等）。今天先掌握"先启动再等"。

    提示（4 行）：
        jobs = [asyncio.create_task(fake_fetch(name, delay)) for name, delay in tasks]
        results = await asyncio.gather(*jobs)
        return list(results)

    注意 create_task 的返回值是 `Task` 对象（不是协程），可以 await，也可以 `.cancel()`。
    """
    # TODO(你·B2): 3 行
    jobs=[asyncio.create_task(fake_fetch(name,delay))for name,delay in tasks]
    results =await asyncio.gather(*jobs)
    return list(results)


# ======================================================================
# demo：看耗时差（这才是"并发"的证据）
# ======================================================================
def demo() -> None:
    tasks = [("a", 0.15), ("b", 0.15), ("c", 0.15)]

    print("=" * 72)
    print("1) 顺序 await：耗时 ≈ 0.45s（三个相加）")
    t0 = time.perf_counter()
    r = asyncio.run(fetch_sequential(tasks))
    print(f"   结果 = {r}")
    print(f"   耗时 = {time.perf_counter() - t0:.2f}s")
    # 【预期】耗时 = 0.45s 左右

    print("=" * 72)
    print("2) gather：耗时 ≈ 0.15s（只等最慢的那个）")
    t0 = time.perf_counter()
    r = asyncio.run(fetch_concurrent(tasks))
    print(f"   结果 = {r}     ← 顺序和传入一致，不按完成顺序")
    print(f"   耗时 = {time.perf_counter() - t0:.2f}s")
    # 【预期】耗时 = 0.15s 左右

    print("=" * 72)
    print("3) create_task：耗时 ≈ 0.15s，但任务可以先启动、后决定怎么等")
    t0 = time.perf_counter()
    r = asyncio.run(fetch_as_tasks(tasks))
    print(f"   结果 = {r}")
    print(f"   耗时 = {time.perf_counter() - t0:.2f}s")

    print("=" * 72)
    print("4) 超时：快的通过，慢的抛 TimeoutError")
    print(f"   fast -> {asyncio.run(fetch_with_timeout('fast', 0.05, 0.3))}")
    try:
        asyncio.run(fetch_with_timeout("slow", 0.5, 0.1))
    except TimeoutError:
        print("   slow -> TimeoutError ✓")


# ======================================================================
# 自测题（不看上面注释能答出来，今天就算过）
#   1. 写了 async def，两个请求就会自动并发吗？为什么？
#   2. gather 返回的顺序是"完成顺序"还是"传入顺序"？
#   3. 为什么不能在协程里用 time.sleep()？
# ======================================================================


if __name__ == "__main__":
    demo()
