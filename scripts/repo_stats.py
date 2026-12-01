"""Day 6 练习：模块、包、uv 与一个真正能用的 CLI 工具。

跑法：
    uv run python scripts/repo_stats.py --path . --top 5      # 本项目真实数据
    uv run python scripts/repo_stats.py --path . --json       # 机器可读
    uv run pytest tests/test_repo_stats.py -q                 # 24 条测试
    uv run pytest -q                                          # 全量：写完应该是 125 passed

7 个 TODO，按 A → B → C 三组做：

    起点（骨架原样，已有 1 条测试自带就绿）                    101 → 102
    A 组 数据层（iter_files / suffix_of / collect）           102 → 111
    B 组 展示层（top_rows / render_table / build_json）       111 → 119
    C 组 CLI 入口（main + argparse 4 个参数）                 119 → 125

C++ 对照：
    #include <filesystem> + 手写递归   → pathlib.rglob("*") 一行
    getopt / 手写 argv 解析            → argparse（自动 --help、自动类型转换）
    std::map<string, Stat>             → dict（有序 + setdefault 累加）
    JSON 手拼字符串                      → json.dumps（自动转义）

三条重点：
    1. **`__name__ == "__main__"`**：只有直接运行时才跑 `main()`；被 import 时跳过。
       不写它，别人 `import repo_stats` 就会顺手执行你的 CLI。
    2. **`argparse` 自动带 `--help`**，而且 `type=int` 会帮你做类型转换和报错。
    3. **`json.dumps(..., ensure_ascii=False)`**：不加这个参数，中文会变成 \\uXXXX。

"看起来像报错其实正常"：骨架状态下 `uv run ruff check .` 会报 `json` 未使用
（B3 还没填），填完 B3 自动消失 —— 全绿后应该是 0 error。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

SUFFIX_NONE = "(无后缀)"
DEFAULT_EXCLUDE = ".git,.venv,__pycache__,.pytest_cache,.ruff_cache"


# ======================================================================
# A 组：数据层 —— 找文件、判后缀、累加统计
# ======================================================================
def iter_files(root: Path, exclude: set[str]) -> Iterator[Path]:
    """递归遍历 root 下的所有**文件**（不含目录），跳过 exclude 里的目录名。

    例（exclude={".venv"}）：
        root/a.py、root/.venv/b.py、root/sub/c.py
        -> 产出 a.py 和 sub/c.py（.venv 里的跳过）

    提示（3 行）：
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if exclude & set(path.parts):   # 路径里任何一段命中排除名单就跳过
                continue
            yield path 

    `rglob("*")` 是"递归 glob"，一次拿到所有层级的东西（含子目录本身，所以要 is_file 过滤）。
    `exclude & set(path.parts)` 用的是**集合交集**：非空说明路径里有被排除的目录。
    """
    # TODO(你·A1): 3 行
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if exclude & set(path.parts):
            continue
        yield path



def suffix_of(path: Path) -> str:
    """返回归一化后的后缀：'.PY' -> '.py'；没有后缀返回 '(无后缀)'。

    例：
        suffix_of(Path("a.py"))        -> ".py"
        suffix_of(Path("A.PY"))        -> ".py"
        suffix_of(Path(".gitignore"))  -> "(无后缀)"    ← 点开头的是隐藏文件，不是后缀
        suffix_of(Path("Makefile"))    -> "(无后缀)"

    提示（1 行）：
        return path.suffix.lower() or SUFFIX_NONE

    `.suffix` 返回的是最后一段后缀（可能为空串）；空串是 falsy，所以 `or` 正好兜底。
    """
    # TODO(你·A2): 1 行
    return path.suffix.lower() or SUFFIX_NONE
    


def collect(files: Iterable[Path]) -> dict[str, dict[str, Any]]:
    """按后缀聚合，返回 {后缀: {"count": 文件数, "bytes": 总字节, "largest": (大小, 文件名)}}。

    例：
        collect([Path("a.py"), Path("b.py")])
        -> {".py": {"count": 2, "bytes": 24, "largest": (16, "a.py")}}

    提示（3 行，循环已经写好了，只填循环体）：
        row = stats.setdefault(key, {"count": 0, "bytes": 0, "largest": (0, "")})
        row["count"] += 1
        row["bytes"] += size
        if size > row["largest"][0]:
            row["largest"] = (size, path.name)

    `setdefault(k, v)`：key 不存在就塞进去并返回 v，存在就直接返回已有的值 ——
    这正是"第一次见要初始化、以后累加"的标准写法（比 if key not in d 少两行）。
    """
    stats: dict[str, dict[str, Any]] = {}
    for path in files:
        key = suffix_of(path)
        size = path.stat().st_size
        # TODO(你·A3): 4 行 —— setdefault 拿行、累加 count/bytes、更新 largest
        row = stats.setdefault(key, {"count": 0, "bytes": 0, "largest": (0, "")})
        row["count"] += 1
        row["bytes"] += size
        if size > row["largest"][0]:
            row["largest"] = (size, path.name)

    return stats


# ======================================================================
# B 组：展示层 —— 排序、渲染、JSON
# ======================================================================
def top_rows(stats: dict[str, dict[str, Any]], n: int) -> list[tuple[str, int, int, str]]:
    """按**总字节降序**取前 n 行，每行是 (后缀, 文件数, 总字节, 最大文件名)。

    例（n=1 时只返回字节最多的那个后缀）。

    提示（2 行）：
        rows = [(k, v["count"], v["bytes"], v["largest"][1]) for k, v in stats.items()]
        return sorted(rows, key=lambda r: r[2], reverse=True)[:n]

    注意这里用 `reverse=True` 而不是 `-r[2]`：只有一级排序，两者等价；
    但字节数是数字，`-r[2]` 也行 —— 昨天 Day 5 学的是"多级排序时别用 reverse"。
    """
    # TODO(你·B1): 2 行
    rows = [(k, v["count"], v["bytes"], v["largest"][1]) for k, v in stats.items()]
    return sorted(rows, key=lambda r: r[2], reverse=True)[:n]


def render_table(rows: list[tuple[str, int, int, str]]) -> str:
    """把 rows 渲染成对齐的文本表，返回字符串（不 print）。

    期望形状（列宽可以不同，但四列都要在，且第一行是表头）：
        后缀           文件数      总字节                    最大文件
        .py               18       58234              agent.py

    提示（约 5 行）：
        lines = [f"{'后缀':<10}{'文件数':>8}{'总字节':>12}{'最大文件':>28}"]
        for suffix, count, total, biggest in rows:
            lines.append(f"{suffix:<10}{count:>8}{total:>12}{biggest:>28}")
        return "\\n".join(lines)

    `:<10` 左对齐占 10 格，`:>8` 右对齐占 8 格 —— 数字右对齐才好比较大小（Day 1 学的格式化）。
    """
    # TODO(你·B2): 约 5 行
    lines = [f"{'后缀':<10}{'文件数':>8}{'总字节':>12}{'最大文件':>28}"]
    for suffix, count, total, biggest in rows:
        lines.append(f"{suffix:<10}{count:>8}{total:>12}{biggest:>28}")
    return "\n".join(lines)


def build_json(stats: dict[str, dict[str, Any]]) -> str:
    """把 stats 转成 JSON 字符串：缩进 2、中文不转义。

    提示（1 行）：
        return json.dumps(stats, ensure_ascii=False, indent=2)

    不加 `ensure_ascii=False`，"(无后缀)" 会输出成 "\\u65e0\\u540e\\u7f00" —— 人看不懂。
    """
    # TODO(你·B3): 1 行
    return json.dumps(stats, ensure_ascii=False, indent=2)


# ======================================================================
# C 组：CLI 入口
# ======================================================================
def main(argv: list[str] | None = None) -> int:
    """解析命令行参数，统计并打印。返回退出码（0 成功，1 目录不存在）。

    argv 参数是有意加的：测试可以传 ["--path", str(tmp), "--json"] 而不碰真实 sys.argv。
    """
    parser = argparse.ArgumentParser(description="按后缀统计仓库文件（不依赖第三方库）")

    # TODO(你·C1): 4 行 —— 加 4 个参数（照下面的注释逐行写）
    #   parser.add_argument("--path", default=".", help="要统计的目录")
    #   parser.add_argument("--top", type=int, default=5, help="显示前 N 类")
    #   parser.add_argument("--json", action="store_true", help="输出 JSON 而不是表格")
    #   parser.add_argument("--exclude", default=DEFAULT_EXCLUDE, help="逗号分隔的排除目录名")
    parser.add_argument("--path", default=".", help="要统计的目录")
    parser.add_argument("--top", type=int, default=5, help="显示前 N 类")
    parser.add_argument("--json", action="store_true", help="输出 JSON 而不是表格")
    parser.add_argument("--exclude", default=DEFAULT_EXCLUDE, help="�逗号分隔的排除目录名")


    args = parser.parse_args(argv)

    root = Path(args.path)
    if not root.is_dir():
        print(f"目录不存在：{root}", file=sys.stderr)
        return 1

    # 下面这段已写好，别改：把 "--exclude a,b" 拆成 {"a", "b"}（集合推导式）
    exclude = {name.strip() for name in args.exclude.split(",") if name.strip()}

    stats = collect(iter_files(root, exclude))

    if args.json:
        print(build_json(stats))
    else:
        print(render_table(top_rows(stats, args.top)))
    return 0


# ======================================================================
# 自测题（不看上面注释能答出来，今天就算过）
#   1. `uv run python -m agent.cli --tool` 里的 -m 做了什么？为什么不写成 agent/cli.py？
#   2. 不加 `if __name__ == "__main__":`，别人 `import repo_stats` 时会怎样？
#   3. `sys.path` 里为什么有 `src/`？`import chunk` 为什么找不到 `scripts/chunk.py`？
# ======================================================================


if __name__ == "__main__":
    sys.exit(main())
