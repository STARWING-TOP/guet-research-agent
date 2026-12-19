"""Day 17 练习：给 agent 加一个 `retrieve` 工具（W4 最后一步）

跑法：
    uv run --extra rag pytest tests/test_retrieve.py -q      # 离线，不加载模型、不打 API
    uv run --extra rag pytest -q                              # 全量：写完应该是 308 passed

两个 TODO：
    format_hits(hits)          给每条片段加编号（1..n）—— 模型引用 [1][2] 用这个编号
    retrieve(query, k)         调 agent.rag.search，包成 JSON 返回

另外要登记（`tools/__init__.py` 里）：把
    from agent.tools import builtin
改成
    from agent.tools import builtin, retrieve
（写成一行，ruff 的 import 排序就不会报 I001）

三条重点：
    1. **编号是引用的前提**：返回里有 `id: 1/2/3`，模型的回答才能写 `[1][2]`，
       用户才能反查到 `source`（这是项目"可追溯"的卖点）。
    2. **docstring 就是 prompt**：`retrieve` 的 docstring 要写清"什么时候该调用"，
       模型靠它判断要不要查资料（Day 7 学的 `tool` 装饰器把 docstring 当描述）。
    "看起来像报错其实正常"：骨架状态下 ruff 会报 json 和 search 未使用（还没填），填完自动消失。

    3. **工具不能太重**：不要在 import 时加载模型（要放在函数内部、延迟加载），
       否则 agent 一启动就先等 20 秒（`agent/rag.py` 已经这么做了）。
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from agent.rag import search
from agent.tools.base import tool

DEFAULT_K = 5


class RetrieveArgs(BaseModel):
    query: str = Field(description="要检索的问题。中文、英文都可以。")
    k: int = Field(default=5, ge=1, le=10, description="返回几条片段（1~10，默认 5）")


# ======================================================================
# A 组：给结果编号
# ======================================================================
def format_hits(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """把检索结果整理成给模型看的格式：每条加一个从 1 开始的 id。

    要求：
        1. 每条只要 `id`、`source`、`text` 三个字段
           （`score` / `rerank_score` 是内部用的，不用给模型）
        2. `id` 从 **1** 开始递增（第 1 条 id=1）
        3. 顺序不变
        4. 空列表 → 返回空列表

    提示（3 行）：
        return [
            {"id": i, "source": h["source"], "text": h["text"]}
            for i, h in enumerate(hits, start=1)
        ]

    解释：
        enumerate(hits, start=1)  →  i 从 1 开始
        {"id": i, "source": ..., "text": ...}  →  只挑这三个字段（不把内部字段漏给模型）
    """
    # TODO(你·A1): 3 行
    raise NotImplementedError("A1: 还没写 format_hits")


# ======================================================================
# B 组：工具本体
# ======================================================================
@tool(RetrieveArgs)
def retrieve(query: str, k: int = DEFAULT_K) -> str:
    """从本地文档库（Chroma 官方文档）检索相关片段。

    任何关于 Chroma 的用法、集合、检索、schema、配置的问题，都必须先调用本工具，
    不要凭记忆回答。返回的每条片段带编号 id，回答时请用 [1][2] 引用这些编号。
    """
    # TODO(你·B1): 2 行
    #   1) hits = search(query, k)
    #   2) return json.dumps({"hits": format_hits(hits)}, ensure_ascii=False)
    raise NotImplementedError("B1: 还没写 retrieve 的函数体")


# ======================================================================
# 自测题
#   1. 为什么结果要编号？不编号会怎样？
#   2. 为什么 retrieve 的 docstring 要写"什么时候必须调用"？
#   3. 为什么不要 import 时加载模型？
# ======================================================================
