"""Day 7 练习：pydantic 数据校验 + typing 注解（W2 第一天）。

跑法：
    uv run pytest tests/test_models.py -q     # 只跑今天这 23 条
    uv run pytest -q                          # 全量：写完应该是 148 passed
    uv run python scripts/models.py           # demo：看非法参数是怎么被拦住的

为什么学这个：
    src/agent/tools/base.py 的核心就是"用 pydantic 模型当唯一事实来源"——
    模型既做校验，又自动生成给大模型看的 JSON Schema。
    今天这个 scripts/models.py 就是 base.py 的迷你版，你自己写一遍，W3 重写 agent 就不用抄。

5 个 TODO：

    起点（骨架原样，3 条测试自带就绿）                        125 → 128
    A 组 定义模型（Field 约束 / Literal）                     128 → 136
    B 组 校验外壳（ValidationError → 人类可读的错误）          136 → 145
    C 组 生成 function calling 的 JSON Schema                 145 → 148

C++ 对照：
    struct + 手写 if 校验            → class XxxArgs(BaseModel)，约束写在 Field 里
    enum class Scope {Title, Body}   → Literal["title", "body"]
    throw std::invalid_argument      → pydantic 自动抛 ValidationError（带字段路径）
    手写 JSON 解析 + 逐字段检查       → model_validate_json(raw)
    给别人看的手写 JSON Schema 字符串  → model_json_schema() 自动生成

三条重点：
    1. **模型是唯一事实来源**：改参数只改模型，校验和 schema 自动跟着变（不会对不上）。
    2. **Field 里的约束会进 Schema**：`ge=1, le=20` 会变成 `minimum/maximum`，
       大模型看到这些约束，乱传参数的次数明显下降。
    3. **ValidationError.errors() 是列表**，每条带 `loc`（哪个字段）、`msg`（为什么），
       要把它们压成一句人话再回给模型 —— 直接抛 traceback 给模型没用。
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError


# ======================================================================
# A 组：定义参数模型
# ======================================================================
class SearchArgs(BaseModel):
    """检索工具的入参（W4 会真用上）。

    目标：让下面的 schema 自动长成这个样子（改完可以跑 demo 看）：
        query  : string, 2 ≤ 长度 ≤ 100, 必填
        top_k  : integer, 1 ≤ 值 ≤ 20, 默认 5
        scope  : "title" | "body" | "all", 默认 "all"
    """

    # TODO(你·A1): 3 行 —— 三个字段，都用 Field(...) 加 description
    #   query: str = Field(min_length=2, max_length=100, description="检索词")
    #   top_k: int = Field(default=5, ge=1, le=20, description="返回条数")
    #   scope: Literal["title", "body", "all"] = Field(default="all", description="检索范围")
    pass


class CalcArgs(BaseModel):
    """计算器工具的入参（项目里已有，这里自己写一遍）。"""

    # TODO(你·A2): 1 行 —— expression: 字符串，至少 1 个字符
    #   expression: str = Field(min_length=1, description="纯算术表达式，例如 (23*47)+100")
    pass


# ======================================================================
# B 组：校验外壳（就是 tools/base.py 里 Tool.run 的核心）
# ======================================================================
def format_errors(err: ValidationError) -> str:
    """把 pydantic 的错误列表压成**一行**人类可读的说明。

    期望：
        format_errors(...) == "query: String should have at least 2 characters"
        多个字段一起错时用 "; " 连接，例如：
        "query: ...; top_k: Input should be less than or equal to 20"

    提示（2 行）：
        pairs = [
            f"{'.'.join(str(x) for x in e['loc']) or '(root)'}: {e['msg']}"
            for e in err.errors()
        ]
        return "; ".join(pairs)

    为什么压成一行：这个字符串要回给大模型当"你参数错了"的提示，
    多行 traceback 只会浪费 token、还看不清哪个字段错。

    注意 `or '(root)'`：整段 JSON 本身语法错时 loc 是空元组，
    不加兜底会输出 ": Invalid JSON: ..."（开头一个孤零零的冒号）。
    """
    # TODO(你·B1): 2 行
    raise NotImplementedError("B1: 还没写 format_errors")


def validate_args(
    model_cls: type[BaseModel], raw_json: str
) -> tuple[dict[str, Any] | None, str | None]:
    """校验一个 JSON 字符串，永远不抛异常。

    返回：(成功的数据 dict, None) 或 (None, 错误说明)

    要求：
    1. 用 `model_cls.model_validate_json(raw_json or "{}")` 校验
       （空的 raw_json 当成 "{}"，因为有的模型会传空串）
    2. 成功 → 返回 `(obj.model_dump(), None)`
       —— 用 model_dump() 转回 dict，因为后面的工具函数只认 dict
    3. 失败（ValidationError）→ 返回 `(None, format_errors(e))`
    4. **不要用裸 raise 把异常放出去**：工具层失败也是一种观测结果，
       交给模型自己决定重试还是换路（这是 base.py 里的设计决策）

    提示（约 6 行）：
        try:
            obj = model_cls.model_validate_json(raw_json or "{}")
        except ValidationError as e:
            return None, format_errors(e)
        return obj.model_dump(), None
    """
    # TODO(你·B2): 约 6 行
    raise NotImplementedError("B2: 还没写 validate_args")


# ======================================================================
# C 组：生成 function calling 需要的 JSON Schema
# ======================================================================
def function_schema(name: str, description: str, model_cls: type[BaseModel]) -> dict[str, Any]:
    """把"名字 + 描述 + 参数模型"拼成 OpenAI function calling 的格式。

    期望结构（三层嵌套，一个 dict 字面量就能写完）：
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": model_cls.model_json_schema(),
            },
        }

    提示（1 行，直接 return 上面这个 dict 字面量）：
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": model_cls.model_json_schema(),
            },
        }

    `description` 为什么重要：它就是模型判断"该不该调这个工具"的全部依据，
    要当 prompt 来写（写清用途 + 什么时候该调 + 什么时候不该调）。
    """
    # TODO(你·C1): 1 行（是个多行 dict 字面量）
    raise NotImplementedError("C1: 还没写 function_schema")


# ======================================================================
# demo：跑起来看非法参数是怎么被拦住的
# ======================================================================
def demo() -> None:
    print("=" * 72)
    print("1) 合法参数：默认值会被自动补上")
    data, err = validate_args(SearchArgs, '{"query": "桂电 培养方案"}')
    print(f"   data = {data}")
    print(f"   err  = {err}")
    # 【预期】data = {'query': '桂电 培养方案', 'top_k': 5, 'scope': 'all'}
    # 【预期】err  = None

    print("=" * 72)
    print("2) 非法参数：三个字段一起错，错误被压成一行")
    _, err = validate_args(SearchArgs, '{"query": "x", "top_k": 99, "scope": "nope"}')
    print(f"   err = {err}")
    # 【预期】query: String should have at least 2 characters; top_k: Input should be
    #        less than or equal to 20; scope: Input should be 'title', 'body' or 'all'

    print("=" * 72)
    print("3) JSON 语法错误也会被拦住（不是崩掉）")
    _, err = validate_args(SearchArgs, "{这不是 json")
    print(f"   err = {err}")
    # 【预期】以 "Invalid JSON" 或类似开头

    print("=" * 72)
    print("4) 自动生成的 JSON Schema（喂给大模型看的就是这个）")
    import json

    schema = function_schema("search", "在本地语料里检索片段", SearchArgs)
    print(json.dumps(schema, ensure_ascii=False, indent=2))
    # 【预期】parameters 里有 properties(query/top_k/scope) 和 required: ["query"]
    #        top_k 带 minimum/maximum，scope 带 enum —— 这些都是 Field 约束自动变的


# ======================================================================
# 自测题（不看上面注释能答出来，今天就算过）
#   1. 为什么说"模型是唯一事实来源"？改一个参数要动几处？
#   2. Field(ge=1, le=20) 除了校验，还产生了什么副作用？（提示：看 demo 第 4 段）
#   3. 校验失败时，为什么不把 ValidationError 直接抛给上层？
# ======================================================================


if __name__ == "__main__":
    demo()
