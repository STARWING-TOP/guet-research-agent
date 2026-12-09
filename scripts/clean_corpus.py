"""Day 11 练习：清洗语料 + 切片（W3 第 2 天）

跑法：
    uv run pytest tests/test_clean_corpus.py -q            # 离线测试（今天这 21 条）
    uv run pytest -q                                       # 全量：写完应该是 235 passed
    uv run python scripts/clean_corpus.py --src <docs目录> --out data/raw/chunks.jsonl --target 100

今天的任务链：**Markdown 原文 → 清洗 → 切片 → 一份 jsonl 语料**
清洗是正则的第一次实战；切片复用 Day 2 写好的 `chunk_text`（不用重写）。

4 个 TODO：

    起点（骨架原样，3 条测试自带就绿）                      210 → 213
    A 组 三个清洗函数（front matter / 行内标记 / 空白）       213 → 226
    B 组 clean_text：把三个函数按**正确顺序**串起来           226 → 231

C++ 对照：
    std::regex                      → re 模块（Python 的引擎快得多）
    std::regex_replace              → re.sub
    手写状态机扫描字符串              → 同样的活，正则 1 行

三条重点：
    1. **顺序有讲究**：先去 front matter（里面有 `---` 和 `:`），再处理行内标记，
       最后合并空白。顺序错了会互相破坏（比如先去空白，front matter 的边界就认不出来了）。
    2. **`(?:...)` vs `(...)`**：清洗时通常用不捕获分组，只有"要保留分组内容"才用捕获
       （比如 `[文字](url)` → 只留文字，就必须捕获）。
    3. **`.*` 别用在标签上**：`<[^>]+>` 比 `<.*?>` 安全，因为后者会跨标签吞。

"看起来像报错其实正常"：骨架状态下 ruff 会报 `re` 未使用（还没用到正则），
填完 A/B 组自动消失 —— 全绿后应该是 0 error。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

# 复用 Day 2 写好的切片函数（同目录，脚本方式运行时可直接 import）
sys.path.insert(0, str(Path(__file__).resolve().parent))
from chunk import chunk_text  # noqa: E402

CHUNK_SIZE = 512
CHUNK_OVERLAP = 64
MIN_CHUNK_CHARS = 80
"""太短的块（比如只有标题）不值得我们花 token 去 embedding。"""


# ======================================================================
# A 组：三个清洗函数
# ======================================================================
def strip_front_matter(text: str) -> str:
    """去掉 Markdown 文件开头的 YAML front matter。

    例：
        ---
        title: Collections
        ---

        # Collections
        -> "# Collections"

    提示（1 行正则）：
        return re.sub(r"\\A---\\s*\\n.*?\\n---\\s*\\n", "", text, flags=re.S)

    逐段解释这个正则：
        \\A          字符串的开头（注意不是 ^，^ 受 re.M 影响会匹配每行）
        ---          三个减号
        \\s*\\n       可能有空白，然后一个换行
        .*?          非贪婪地吃中间所有内容（含换行，所以要 re.S）
        \\n---        换行 + 三个减号
        \\s*\\n       可能有空白 + 换行

    如果文件没有 front matter，这个正则会**原样返回**（匹配不到就不替换）——
    所以调用方不用先判断。

    坑：别把 `[\\s\\S]*?` 和 `.*?` 混着用（前者在 re.S 下是等价的，但更慢）；
    也别用贪婪的 `.*`，那会一口吞到文件里最后一个 `---`。
    """
    # TODO(你·A1): 1 行
    return re.sub(r"\A---\s*\n.*?\n---\s*\n", "", text, flags=re.S)


def strip_inline_markup(text: str) -> str:
    """去掉行内标记：HTML 标签、图片、链接（只留文字）、强调符号、行内代码。

    要求（顺序有讲究，从"最容易破坏别的"到"最不容易"）：

        ① 删图片：![alt](url)          → 整个删掉
        ② 链接只留文字：[文字](url)     → 文字
        ③ HTML/JSX 标签：<Note>x</Note> → x
        ④ 粗体：**粗体**               → 粗体
        ⑤ 行内代码：`代码`             → 代码

    提示（5 行）：
        text = re.sub(r"!\\[[^\\]]*\\]\\([^)]*\\)", "", text)
        text = re.sub(r"\\[([^\\]]+)\\]\\([^)]*\\)", r"\\1", text)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\\*\\*([^*]+)\\*\\*", r"\\1", text)
        return re.sub(r"`([^`]+)`", r"\\1", text)

    逐行解释：
        第 1 行：`!` + `[` + 任意非 `]` + `]` + `(` + 任意非 `)` + `)` —— 整块删掉
        第 2 行：`[` 捕获文字 `]` `(` url `)` —— 替换成 `\\1`（第一组）
        第 3 行：`<` + 一个或多个"不是 >" + `>` —— 注意是 `[^>]+` 而不是 `.*?`
        第 4/5 行：把包裹的符号去掉，保留捕获的内容

    为什么 ① 必须在 ② 前面：图片语法 `![alt](url)` 也满足链接的语法。
    反过来先处理链接，会留下一个孤零零的 `!`。

    为什么用 `[^\\]]+` 而不是 `.+?`：前者遇到 `]` 就停，不会跨到下一个链接里。
    """
    # TODO(你·A2): 5 行
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    return re.sub(r"`([^`]+)`", r"\1", text)
    


def normalize_whitespace(text: str) -> str:
    """把空白整理干净：去行尾空白、合并多余空行、去掉首尾空白。

    要求：
        1. 每行末尾的空格/制表符删掉（不然切片时白占长度）
        2. 3 个及以上连续换行 → 2 个（一个空行）
        3. 整个字符串 strip()

    提示（3 行）：
        text = re.sub(r"[ \\t]+$", "", text, flags=re.M)
        text = re.sub(r"\\n{3,}", "\\n\\n", text)
        return text.strip()

    逐行解释：
        第 1 行：`[ \\t]+$` —— 行尾的空格或制表符；**必须加 re.M**，否则 `$` 只匹配整个字符串末尾
        第 2 行：`\\n{3,}` —— 3 个以上换行，换成 2 个（保留一个空行分段）

    坑：`re.sub(r"^$", "", text)` 在没加 `re.M` 时什么都不做（`^`/`$` 只匹配整体首尾）。
    """
    # TODO(你·A3): 3 行
    text = re.sub(r"[ \t]+$", "", text, flags=re.M)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()



# ======================================================================
# B 组：把三个函数串成一条流水线
# ======================================================================
def clean_text(text: str) -> str:
    """完整的清洗流水线。**顺序很重要**，按下面四步：

        ① 去 front matter          （它里面有 `---` 和 `:`，先干掉）
        ② 去掉代码围栏标记          （```python / ``` 这两类行，但**保留代码内容**）
        ③ 去掉行内标记              （调用 strip_inline_markup）
        ④ 整理空白                  （调用 normalize_whitespace）

    提示（4 行）：
        text = strip_front_matter(text)
        text = re.sub(r"(?m)^```[a-zA-Z]*\\s*$", "", text)
        text = strip_inline_markup(text)
        return normalize_whitespace(text)

    逐段解释：
        `(?m)` 等价于 flags=re.M（写在正则内部的内联 flag，效果一样）
        `^```[a-zA-Z]*\\s*$` —— 一整行只有 ``` 加上可能的语言名（```python）
        **只删围栏，不删里面的代码**：代码对检索有价值，以后有人问"怎么写这个函数"就靠它

    为什么 ② 必须在 ③ 之前：围栏行是 ``` 开头，如果先做行内处理，
    `` `([^`]+)` `` 会把三引号当成行内代码处理，把 ``` 配错对。
    """
    # TODO(你·B1): 4 行
    text = strip_front_matter(text)
    text = re.sub(r"(?m)^```[a-zA-Z]*\s*$", "", text)
    text = strip_inline_markup(text)
    return normalize_whitespace(text)


# ======================================================================
# 已写好：读目录（Day 6 的 pathlib 知识）
# ======================================================================
def load_docs(root: Path) -> Iterator[tuple[str, str]]:
    """遍历目录下所有 .md / .mdx，产出 (相对路径, 原文)。

    相对路径很重要：以后引用要能说"来自 docs/collections.md"。
    """
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".md", ".mdx"} or not path.is_file():
            continue
        yield str(path.relative_to(root)).replace("\\", "/"), path.read_text(
            encoding="utf-8", errors="ignore"
        )


# ======================================================================
# 已写好：切片 + 写出 jsonl
# ======================================================================
def build_chunks(root: Path, target: int = 100) -> list[dict[str, Any]]:
    """清洗 + 切片，返回 chunk 列表（每块带 source / index / text）。"""
    chunks: list[dict[str, Any]] = []
    for rel_path, raw in load_docs(root):
        cleaned = clean_text(raw)
        for i, piece in enumerate(chunk_text(cleaned, CHUNK_SIZE, CHUNK_OVERLAP)):
            text = piece.strip()
            if len(text) < MIN_CHUNK_CHARS:
                continue  # 短块（只有标题/空段）丢掉
            chunks.append({"source": rel_path, "index": i, "text": text})
            if len(chunks) >= target:
                return chunks
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser(description="清洗 markdown 语料并切片")
    parser.add_argument("--src", required=True, type=Path, help="文档目录")
    parser.add_argument("--out", default=Path("data/raw/chunks.jsonl"), type=Path)
    parser.add_argument("--target", default=100, type=int, help="最多产出多少块")
    args = parser.parse_args()

    if not args.src.is_dir():
        print(f"目录不存在: {args.src}")
        return 1

    chunks = build_chunks(args.src, args.target)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    print(f"写入 {len(chunks)} 块 → {args.out}")
    if chunks:
        print(f"平均长度 {sum(len(c['text']) for c in chunks) // len(chunks)} 字符")
        print(f"来源文件数 {len({c['source'] for c in chunks})}")
        print("\n--- 第一块预览 ---")
        print(chunks[0]["text"][:300])
    return 0


# ======================================================================
# 自测题
#   1. `.*` 和 `.*?` 的区别？洗标签时为什么用 `[^>]+` 而不是 `.*?`？
#   2. 为什么去图片必须在"链接只留文字"之前？
#   3. 为什么 `re.sub(r"^$", "", text)` 什么都没做，加 `re.M` 就有效？
# ======================================================================


if __name__ == "__main__":
    sys.exit(main())
