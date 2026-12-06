"""Day 9 练习的测试：**全部离线**，不花一分钱、不需要网络。

做法：用 `httpx.MockTransport` 拦在传输层，返回预先写好的假 JSON / 假 SSE。
这叫 mock —— 测的是"我们的代码有没有正确处理响应"，不是"模型答得好不好"。

跑法：uv run pytest tests/test_api_client.py -q
"""

from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from api_client import (  # noqa: E402
    DEFAULT_MODEL,
    PRICE_INPUT_PER_M,
    PRICE_OUTPUT_PER_M,
    chat,
    estimate_cost,
    make_client,
    stream_chat,
)

# ======================================================================
# 假响应：按 OpenAI / DeepSeek 的真实格式手写
# ======================================================================
CHAT_OK: dict[str, Any] = {
    "id": "chatcmpl-fake",
    "object": "chat.completion",
    "created": 0,
    "model": DEFAULT_MODEL,
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "你好！"},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 9, "completion_tokens": 2, "total_tokens": 11},
}


def _sse_chunk(text: str) -> str:
    """造一块流式数据（SSE 格式：data: {...} 后面跟两个换行）。"""
    payload = {
        "id": "chunk-1",
        "object": "chat.completion.chunk",
        "created": 0,
        "model": DEFAULT_MODEL,
        "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}],
    }
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


def _sse_usage_only() -> str:
    """流式最后一块：只带 usage、没有 content（真实 API 就是这样）。"""
    payload = {
        "id": "chunk-1",
        "object": "chat.completion.chunk",
        "created": 0,
        "model": DEFAULT_MODEL,
        "choices": [],
        "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
    }
    return "data: " + json.dumps(payload) + "\n\n"


SSE_OK = (
    _sse_chunk("你") + _sse_chunk("好") + _sse_chunk("！")
    + _sse_usage_only() + "data: [DONE]\n\n"
)


def _make_mock(
    response_json: dict | None = None,
    sse_text: str | None = None,
) -> tuple[Any, list[dict]]:
    """造一个假客户端 + 记录"服务端收到了什么请求"。

    返回 (client, seen)：seen 会被 handler 追加，测试里可以断言我们发出去的请求内容。
    """
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        seen.append(body)
        if body.get("stream"):
            return httpx.Response(
                200, headers={"content-type": "text/event-stream"}, text=sse_text or SSE_OK
            )
        return httpx.Response(200, json=response_json or CHAT_OK)

    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    return make_client("test-key", "http://fake.local", http_client=http_client), seen


# ======================================================================
# 【预习】三条现在就是绿的
# ======================================================================
def test_mock_transport_never_hits_network() -> None:
    """MockTransport 拦住了所有请求：即便 base_url 是瞎写的，也不会报连接错误。"""
    client, _ = _make_mock()
    resp = client.chat.completions.create(
        model=DEFAULT_MODEL, messages=[{"role": "user", "content": "hi"}]
    )
    assert resp.choices[0].message.content == "你好！"


def test_price_constants_are_as_expected() -> None:
    """价目表是对的（2 元/百万 输入，8 元/百万 输出）。"""
    assert PRICE_INPUT_PER_M == 2.0
    assert PRICE_OUTPUT_PER_M == 8.0


def test_make_client_returns_openai_compatible_object() -> None:
    client, _ = _make_mock()
    assert hasattr(client, "chat")
    assert hasattr(client.chat, "completions")


# ======================================================================
# A 组：chat()
# ======================================================================
def test_chat_returns_content() -> None:
    client, _ = _make_mock()
    got = chat(client, [{"role": "user", "content": "hi"}])
    assert got == "你好！"


def test_chat_sends_model_and_messages() -> None:
    """断言我们真的把 model 和 messages 发出去了（检查服务端收到的请求体）。"""
    client, seen = _make_mock()
    chat(client, [{"role": "user", "content": "hi"}])
    assert len(seen) == 1
    assert seen[0]["model"] == DEFAULT_MODEL
    assert seen[0]["messages"] == [{"role": "user", "content": "hi"}]


def test_chat_uses_custom_model() -> None:
    client, seen = _make_mock()
    chat(client, [{"role": "user", "content": "hi"}], model="deepseek-reasoner")
    assert seen[0]["model"] == "deepseek-reasoner"


def test_chat_does_not_ask_for_stream() -> None:
    client, seen = _make_mock()
    chat(client, [{"role": "user", "content": "hi"}])
    assert not seen[0].get("stream"), "非流式不能带 stream=True"


def test_chat_empty_content_becomes_empty_string() -> None:
    """content 为 null 时，返回值要是空字符串而不是 None（类型注解承诺 str）。"""
    null_json = json.loads(json.dumps(CHAT_OK))
    null_json["choices"][0]["message"]["content"] = None
    client, _ = _make_mock(response_json=null_json)
    assert chat(client, [{"role": "user", "content": "hi"}]) == ""


# ======================================================================
# B 组：stream_chat()
# ======================================================================
def test_stream_yields_pieces_in_order() -> None:
    client, _ = _make_mock()
    pieces = list(stream_chat(client, [{"role": "user", "content": "hi"}]))
    assert pieces == ["你", "好", "！"]


def test_stream_concatenates_to_full_text() -> None:
    client, _ = _make_mock()
    assert "".join(stream_chat(client, [{"role": "user", "content": "hi"}])) == "你好！"


def test_stream_is_a_generator() -> None:
    """必须是生成器：调用时不发请求，迭代时才发。"""
    client, seen = _make_mock()
    gen = stream_chat(client, [{"role": "user", "content": "hi"}])
    assert inspect.isgenerator(gen), "要用 yield 写，不要返回 list"
    assert seen == [], "调用生成器时不该已经发出请求"
    list(gen)
    assert len(seen) == 1


def test_stream_request_sets_stream_true() -> None:
    client, seen = _make_mock()
    list(stream_chat(client, [{"role": "user", "content": "hi"}]))
    assert seen[0].get("stream") is True


def test_stream_skips_usage_only_chunk() -> None:
    """最后一块只有 usage、没有 choices —— 不能被当内容吐出来，也不能报错。"""
    client, _ = _make_mock()
    pieces = list(stream_chat(client, [{"role": "user", "content": "hi"}]))
    assert len(pieces) == 3, f"应该只吐出 3 块，实际 {len(pieces)} 块：{pieces}"


def test_stream_empty_response() -> None:
    """服务端一块内容都没有（只有 [DONE]）→ 得到空列表，不报错。"""
    client, _ = _make_mock(sse_text="data: [DONE]\n\n")
    assert list(stream_chat(client, [{"role": "user", "content": "hi"}])) == []


# ======================================================================
# C 组：estimate_cost()
# ======================================================================
def test_cost_zero() -> None:
    assert estimate_cost(0, 0) == 0.0


def test_cost_input_only() -> None:
    assert estimate_cost(1_000_000, 0) == pytest.approx(PRICE_INPUT_PER_M)


def test_cost_output_only() -> None:
    assert estimate_cost(0, 1_000_000) == pytest.approx(PRICE_OUTPUT_PER_M)


def test_cost_real_small_numbers() -> None:
    # 9 输入 + 1 输出：9/1e6*2 + 1/1e6*8 = 0.000018 + 0.000008
    assert estimate_cost(9, 1) == pytest.approx(0.000026)


def test_cost_is_output_heavier() -> None:
    """同样 1000 token，输出比输入贵 4 倍。"""
    assert estimate_cost(0, 1000) == pytest.approx(estimate_cost(1000, 0) * 4)


def test_cost_returns_float() -> None:
    assert isinstance(estimate_cost(10, 10), float)
