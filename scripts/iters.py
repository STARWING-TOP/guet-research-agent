"""Day 5 练习：推导式、生成器、排序。

跑法：
    uv run pytest tests/test_iters.py -q     # 只跑今天这 28 条
    uv run pytest -q                         # 全量：写完应该是 101 passed
    uv run python scripts/iters.py           # 看 demo 的【预期】输出

今天要填 7 个 TODO，分三组（数字是实测的，盯着它走）：

    起点（骨架原样）                                                      73 → 78
    A 组 推导式 + 内置聚合（sorted(key=) / enumerate / 生成器表达式）      78 → 86
    B 组 生成器（yield / 惰性 / islice / 只能迭代一次）                    86 → 96
    C 组 排序与去重（多级排序 / dict.fromkeys 保序去重）                    96 → 101

（骨架里已经有 5 条是绿的：3 条预习 + 2 条"参数校验已写好"的自带测试。
  ruff 在骨架状态下会报 `Counter` / `islice` 未使用 —— 那是 TODO 还没填导致的，
  填完 A1 和 B3 自动消失，全绿后 ruff 应 0 error。）

C++ 对照：
    C++ 的 vector 一次算完           → Python 生成器"要一个算一个"（惰性）
    C++ 的 std::sort(comp)          → sorted(key=...)（key 不是比较器，是"取排序依据"）
    多级排序：写比较器 if/else       → Python 一个 tuple `key=lambda x: (a, -b)`
    去重：sort + unique              → set（无序）或 dict.fromkeys（保序）

三条重点（今天的自测题就在这三条里）：
    1. 生成器**只能迭代一次**。被 list()/sum() 消费后再遍历就是空的 —— 这是 W4 处理语料时的高频坑。
    2. **调用一个含 yield 的函数，函数体一行都不执行**，只是造出一个生成器对象。
       所以 read_lines() 不会在你调用时读文件，只有第一次 next() 才读。
    3. `key=lambda x: -x.n` 和 `reverse=True` **不等价**：
       reverse=True 会把**所有层级**都翻过来；多级排序里"一级升、二级降"只能用 `(a, -b)`。
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator
from itertools import islice
from pathlib import Path
from typing import Any

# 复用 Day 4 写的 Chunk（跨天复用，这就是为什么 Day 4 那四个字段要设计好）
from oop import Chunk


# ======================================================================
# A 组：推导式 + 内置聚合
# ======================================================================
def top_words(text: str, k: int) -> list[tuple[str, int]]:
    """按词频降序返回前 k 个词，**同频时按词的字母序升序**。

    例：
        top_words("b a b c a", 2)  -> [('a', 2), ('b', 2)]   # a、b 都是 2 次，字母序 a 在前
        top_words("b b a", 1)      -> [('b', 2)]
        top_words("", 3)           -> []

    为什么不能直接 `Counter(...).most_common(k)`：
        most_common 在**同频**时的顺序是不保证的（取决于插入顺序），
        测试要求"同频按字母序"，所以必须自己写排序。

    提示（2 行）：
        items = Counter(text.split()).items()          # dict_items，可迭代
        return sorted(items, key=lambda kv: (-kv[1], kv[0]))[:k]

    注意 key 返回的是一个 **tuple**：
        第一个元素 -kv[1] → 次数取负数 = 次数降序
        第二个元素 kv[0]  → 词本身 = 字母序升序
        Python 按 tuple 逐位比较，这就是"多级排序"的全部秘密（不需要 C++ 那种比较器）。
    """
    # TODO(你·A1): 2 行
    items=Counter(text.split()).items()  # dict_items，可迭代
    return sorted(items, key=lambda kv: (-kv[1], kv[0]))[:k]
    


def first_overlong(lines: Iterable[str], limit: int) -> int | None:
    """返回第一个长度超过 limit 的**行号**（从 1 开始），全部合规返回 None。

    例：
        first_overlong(["abc", "de", "fghij"], 3)  -> 3      # 第 3 行 5 > 3
        first_overlong(["ab", "cd"], 5)            -> None
        first_overlong([], 10)                     -> None

    提示（1 行，用生成器表达式 + next 的默认值）：
        return next((i for i, line in enumerate(lines, start=1)
                     if len(line) > limit), None)

    enumerate(lines, start=1) 让行号从 1 开始 —— 报错时人说"第几行"，不说"第几个下标"。
    next(生成器, None) 的意思是：拿第一个值，没有就给 None（不会抛 StopIteration）。
    """
    # TODO(你·A2): 1 行
    return next((i for i, line in enumerate(lines, start=1) 
    if len(line) > limit), None) 
                
    


# ======================================================================
# B 组：生成器
# ======================================================================
def read_lines(path: str | Path) -> Iterator[str]:
    """逐行读取文本文件，跳过空白行，去掉行尾换行符。内存 O(1)（一次只持有一行）。

    要求：
    1. **用生成器写**（函数体里出现 yield），不要先 `read_text().splitlines()`
       —— 那样会把整个文件读进内存，10 万行就爆了。
    2. 跳过"去掉空白后为空"的行。
    3. 行尾的换行符要去掉，但**行尾的空格要保留**（`"abc  "` 读出来还是 `"abc  "`）。

    提示（约 5 行）：
        with Path(path).open(encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\\n")
                if line.strip():
                    yield line

    三个细节值得记住：
        * `for line in f` 逐行迭代文件对象，本身就**不占内存**（不是一次读入）。
        * `rstrip("\\n")` 只去换行；如果用 `.strip()` 会把行首行尾的空格全吃掉，测试会红。
        * `if line.strip()` 判断"是不是空白行"，而 yield 的是**没被 strip 的** line。
    """
    # TODO(你·B1): 约 5 行
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.strip():
                yield line


def iter_chunks(text: str, size: int, overlap: int) -> Iterator[str]:
    """Day 2 的 chunk_text 的**生成器版**：一块一块地吐，不把整个列表建出来。

    参数校验我已经照 Day 2 抄好了（下面这段，别改）。
    你只需要把"切块的循环"写成 yield 版（约 5 行）。

    提示（照 Day 2 的循环改，把 append 换成 yield）：
        step = size - overlap
        for i in range(0, len(text), step):
            yield text[i:i + size]
            if i + size >= len(text):
                break

    和 Day 2 的差别只有一个：Day 2 是"攒够所有块再 return 一个 list"，
    这里是"要一块算一块" —— 所以处理 100MB 语料时，内存里永远只有一块。

    Args:
        text:    原文
        size:    每块的目标长度
        overlap: 相邻块重叠的字符数
    """
    if size <= 0:
        raise ValueError(f"size 必须大于 0，收到 {size}")
    if overlap < 0:
        raise ValueError(f"overlap 不能为负，收到 {overlap}")
    if overlap >= size:
        raise ValueError(f"overlap({overlap}) 必须小于 size({size})")

    # TODO(你·B2): 约 5 行
    step = size - overlap
    for i in range(0, len(text), step):
            yield text[i:i+size]
            
            if i + size >= len(text):
                break


def take(items: Iterable[Any], n: int) -> list[Any]:
    """从任意可迭代对象里取前 n 个，返回 list。

    例：
        take([1, 2, 3, 4], 2)   -> [1, 2]
        take([1], 5)            -> [1]

    关键要求：对**生成器**调用时，只能拉动 n 次，不能把它跑完。
        （测试里用一个"每拉一次就记一笔"的生成器验证这一点）

    提示（1 行）：
        return list(islice(items, n))

    为什么不用 `list(items)[:n]`：那会把无限生成器跑死。islice 是"惰性切片"。
    """
    # TODO(你·B3): 1 行
    return list(islice(items, n))


# ======================================================================
# C 组：排序与去重
# ======================================================================
def unique_sources(chunks: list[Chunk]) -> list[str]:
    """取出所有 chunk 的 source，去重，并**保持第一次出现的顺序**。

    例：
        unique_sources([Chunk(...source="b.md"...), Chunk(...source="a.md"...),
                        Chunk(...source="b.md"...)])  -> ["b.md", "a.md"]

    为什么不用 set：
        set 去重最快，但**顺序没了**（每次跑的顺序可能不同，测试挂、日志乱）。
        要"去重 + 保序"，标准写法是 dict（3.7 起保证插入顺序）：
            list(dict.fromkeys(生成器表达式))

    提示（1 行）：
        return list(dict.fromkeys(c.source for c in chunks))
    """
    # TODO(你·C1): 1 行
    return list(dict.fromkeys(c.source for c in chunks))

def sort_chunks(chunks: list[Chunk]) -> list[Chunk]:
    """按「source 升序，同 source 内按长度降序」排序，返回**新列表**（不改原列表）。

    例（source / len）：
        ("guet.md", 10)、("a.md", 5)、("guet.md", 30)
        -> ("a.md", 5)、("guet.md", 30)、("guet.md", 10)

    提示（1 行）：
        return sorted(chunks, key=lambda c: (c.source, -c.len))

    为什么不能写 `sorted(chunks, key=lambda c: (c.source, c.len), reverse=True)`：
        reverse=True 会把**两级都翻**，source 也变成降序了。
        这正是今天自测的第 3 题，tests 里有一条现成的对比测试。
    """
    # TODO(你·C2): 1 行
    return sorted(chunks, key=lambda c: (c.source, -c.len))


# ======================================================================
# demo：跑起来对着【预期】看（前几条会崩是正常的，TODO 还没填）
# ======================================================================
def demo() -> None:
    print("=" * 70)
    print("1) 生成器是惰性的：调用它不执行，next() 才执行")
    print("   （下面这行打印完之后，计数器的输出才会出现）")

    def countdown(n: int):
        while n > 0:
            print(f"   产生 {n}")
            yield n
            n -= 1

    g = countdown(3)
    print("   刚调用完 countdown(3) —— 什么都没发生")
    print(f"   第一次 next(g) = {next(g)}")
    print(f"   剩下的 list(g) = {list(g)}")
    # 【预期】
    #    刚调用完 countdown(3) —— 什么都没发生
    #    产生 3
    #    第一次 next(g) = 3
    #    产生 2
    #    产生 1
    #    剩下的 list(g) = [2, 1]

    print("=" * 70)
    print("2) 坑：生成器只能迭代一次")
    g2 = (x * 2 for x in range(3))
    print(f"   第一次 list(g2) = {list(g2)}")  # 【预期】[0, 2, 4]
    print(f"   第二次 list(g2) = {list(g2)}")  # 【预期】[]
    print("   Python 不会报错，只是安静地给你空列表 —— 这个坑最难查")

    print("=" * 70)
    print("3) 多级排序：一个 tuple 搞定'一级升、二级降'")
    rows = [("guet.md", 10), ("a.md", 5), ("guet.md", 30)]
    print(f"   key=(source, -len)  -> {sorted(rows, key=lambda r: (r[0], -r[1]))}")
    # 【预期】[('a.md', 5), ('guet.md', 30), ('guet.md', 10)]
    by_reverse = sorted(rows, key=lambda r: (r[0], r[1]), reverse=True)
    print(f"   key=(source, len), reverse=True -> {by_reverse}")
    # 【预期】[('guet.md', 30), ('guet.md', 10), ('a.md', 5)]   ← source 也被翻了，这不是我们要的

    print("=" * 70)
    print("4) 真数据：拿 Day 1 的 .env.example 跑一遍 read_lines")
    env = Path(__file__).resolve().parents[1] / ".env.example"
    if env.exists():
        lines = list(read_lines(env))
        print(f"   {env.name} 有 {len(lines)} 行有效内容，前 3 行：")
        for line in take(lines, 3):
            print(f"     {line}")
        # 【预期】空行被跳过；但注释行**不会**被跳过（read_lines 只管读，不管解析）
        #     .env.example 有 6 行有效内容，前 3 行：
        #       # 复制这个文件为 .env，然后填入真实 key。...
        #       DEEPSEEK_API_KEY=sk-your-key-here
        #       DEEPSEEK_BASE_URL=https://api.deepseek.com
        # 过滤注释是 parse_env 的职责 —— "读"和"解析"要分开，这是 W4 处理语料的前提
    else:
        print(f"   找不到 {env}，跳过")


# ======================================================================
# 收工前的自测题（不看上面注释能答出来，今天就算过）
#   1. 调用一个含 yield 的函数，函数体执行了吗？什么时候才执行？
#   2. 生成器被 sum() / list() 消费后，再 for 一遍会怎样？为什么不报错？
#   3. sorted(key=lambda x: -x.n) 和 sorted(key=..., reverse=True) 在什么情况下结果不同？
# ======================================================================


if __name__ == "__main__":
    demo()
