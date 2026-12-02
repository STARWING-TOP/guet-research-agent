"""Day 7 练习的测试。跑法：uv run pytest tests/test_models.py -q

注意两件事：
1. 今天测的是**校验行为**，所以大量用 `pytest.raises(ValidationError)`。
2. 骨架阶段 `SearchArgs.model_fields` 是空的（类体里只有 pass），
   所以 A 组会以"字段缺失"失败，这是预期，不是环境坏了。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pydantic import BaseModel, Field, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from models import (  # noqa: E402
    CalcArgs,
    SearchArgs,
    format_errors,
    function_schema,
    validate_args,
)

# ======================================================================
# 【预习】三条现在就是绿的：pydantic 本身的行为
# ======================================================================


def test_pydantic_is_v2() -> None:
    """v1 和 v2 的 API 完全不同（v2 用 model_validate_json / model_dump）。"""
    import pydantic

    assert pydantic.VERSION.startswith("2."), "本项目要求 pydantic v2"


def test_validation_error_carries_loc_and_msg() -> None:
    """pydantic 报错的结构：每条错误都有 loc（哪个字段）和 msg（为什么）。"""

    class Demo(BaseModel):
        n: int = Field(ge=1)

    with pytest.raises(ValidationError) as ei:
        Demo(n=0)
    err = ei.value.errors()[0]
    assert err["loc"] == ("n",)
    assert "greater than or equal to 1" in err["msg"]


def test_extra_fields_are_ignored_by_default() -> None:
    """v2 默认忽略多余字段（不会报错），这点常被误解。"""

    class Demo(BaseModel):
        a: int

    assert Demo(a=1, b="多余的").model_dump() == {"a": 1}


# ======================================================================
# A 组：SearchArgs / CalcArgs 的字段定义
# ======================================================================
def test_search_args_has_three_fields() -> None:
    assert set(SearchArgs.model_fields) == {"query", "top_k", "scope"}


def test_search_args_query_required() -> None:
    with pytest.raises(ValidationError):
        SearchArgs()  # 没有 query


def test_search_args_defaults() -> None:
    args = SearchArgs(query="桂电")
    assert args.top_k == 5
    assert args.scope == "all"


def test_search_args_query_min_length() -> None:
    with pytest.raises(ValidationError):
        SearchArgs(query="x")  # 1 个字符 < 2


def test_search_args_query_max_length() -> None:
    with pytest.raises(ValidationError):
        SearchArgs(query="长" * 101)  # 101 > 100
    assert SearchArgs(query="长" * 100).query == "长" * 100  # 正好 100 可以


def test_search_args_top_k_bounds() -> None:
    assert SearchArgs(query="桂电", top_k=1).top_k == 1
    assert SearchArgs(query="桂电", top_k=20).top_k == 20
    with pytest.raises(ValidationError):
        SearchArgs(query="桂电", top_k=0)  # 小于 1
    with pytest.raises(ValidationError):
        SearchArgs(query="桂电", top_k=21)  # 大于 20


def test_search_args_scope_literal() -> None:
    for ok in ("title", "body", "all"):
        assert SearchArgs(query="桂电", scope=ok).scope == ok
    with pytest.raises(ValidationError):
        SearchArgs(query="桂电", scope="everything")


def test_calc_args_needs_non_empty_expression() -> None:
    assert CalcArgs(expression="1+1").expression == "1+1"
    with pytest.raises(ValidationError):
        CalcArgs(expression="")


# ======================================================================
# B 组：format_errors / validate_args
# ======================================================================
def _make_error(**kwargs: object) -> ValidationError:
    """造一个真实的 ValidationError（不 mock，用真的）。"""
    with pytest.raises(ValidationError) as ei:
        SearchArgs(**kwargs)  # type: ignore[arg-type]
    return ei.value


def test_format_errors_single_field() -> None:
    msg = format_errors(_make_error(query="x"))
    assert msg.startswith("query: ")
    assert "at least 2 characters" in msg


def test_format_errors_multiple_fields_joined() -> None:
    msg = format_errors(_make_error(query="x", top_k=99))
    assert "query: " in msg and "top_k: " in msg
    assert "; " in msg, "多个字段要用 '; ' 连接"
    assert "\n" not in msg, "必须压成一行（要回给模型当提示）"


def test_format_errors_root_level_uses_root() -> None:
    """整段 JSON 语法错时 loc 是空元组 —— 必须兜底成 '(root)'，否则开头是个孤零零的冒号。"""
    _, err = validate_args(SearchArgs, "{这不是 json")
    assert err is not None and err.startswith("(root): "), f"实际是：{err!r}"


def test_validate_args_ok() -> None:
    data, err = validate_args(SearchArgs, '{"query": "桂电 培养方案"}')
    assert err is None
    assert data == {"query": "桂电 培养方案", "top_k": 5, "scope": "all"}


def test_validate_args_returns_dict_not_model() -> None:
    data, _ = validate_args(CalcArgs, '{"expression": "1+1"}')
    assert isinstance(data, dict), "要给后面的工具函数用 dict，不是模型对象"


def test_validate_args_invalid_returns_none_and_message() -> None:
    data, err = validate_args(SearchArgs, '{"query": "x"}')
    assert data is None
    assert err is not None and "query" in err


def test_validate_args_bad_json_is_caught() -> None:
    data, err = validate_args(SearchArgs, "{这不是 json")
    assert data is None
    assert err is not None, "JSON 语法错也要被拦住，不能抛出去"


def test_validate_args_empty_string_means_empty_object() -> None:
    # 有的模型会传空串；当成 "{}" 处理 → 缺少 query → 报错，但不能崩
    data, err = validate_args(SearchArgs, "")
    assert data is None
    assert err is not None and "query" in err


def test_validate_args_extra_field_ignored() -> None:
    data, err = validate_args(SearchArgs, '{"query": "桂电", "恶意字段": 1}')
    assert err is None
    assert "恶意字段" not in data


# ======================================================================
# C 组：function_schema
# ======================================================================
def test_function_schema_shape() -> None:
    schema = function_schema("search", "在本地语料里检索片段", SearchArgs)
    assert schema["type"] == "function"
    fn = schema["function"]
    assert fn["name"] == "search"
    assert fn["description"] == "在本地语料里检索片段"
    assert "parameters" in fn


def test_function_schema_carries_constraints() -> None:
    """Field 的约束会进 schema —— 这是它最大的价值（大模型能看到边界）。"""
    params = function_schema("search", "d", SearchArgs)["function"]["parameters"]
    assert set(params["properties"]) == {"query", "top_k", "scope"}
    assert params["required"] == ["query"]
    assert params["properties"]["query"]["minLength"] == 2
    assert params["properties"]["top_k"]["minimum"] == 1
    assert params["properties"]["top_k"]["maximum"] == 20
    assert params["properties"]["scope"]["enum"] == ["title", "body", "all"]


def test_function_schema_descriptions_are_passed_through() -> None:
    """description 是给模型看的 prompt，必须真的传下去。"""
    props = function_schema("search", "d", SearchArgs)["function"]["parameters"]["properties"]
    assert props["query"]["description"] == "检索词"
    assert props["top_k"]["description"] == "返回条数"
