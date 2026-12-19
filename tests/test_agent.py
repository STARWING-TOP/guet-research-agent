"""W5 改造①（自检 + 重检索）的测试：**全离线**，用脚本化假模型。

跑法：uv run --extra rag pytest tests/test_agent.py -q

假模型返回的"响应"只用 `SimpleNamespace` 拼出 OpenAI 的三个字段：
    resp.choices[0].message.content
    resp.choices[0].message.tool_calls[i].id / .function.name / .function.arguments
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

import agent.agent as agent_mod
from agent.agent import SYSTEM_PROMPT, retrieve_guard, run_agent


class FakeLLM:
    """按剧本依次返回响应；每次把收到的 messages 深拷贝存下来。"""

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.seen: list[list[dict[str, Any]]] = []
        self.usage = "fake-usage"

    def chat(self, messages: list[dict[str, Any]], tools: Any = None) -> Any:
        self.seen.append(json.loads(json.dumps(messages, ensure_ascii=False)))
        return self.script.pop(0)


def answer(text: str) -> Any:
    """一条"直接回答"（没有 tool_calls）。"""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=None))]
    )


def wants(*calls: tuple[str, str]) -> Any:
    """一条"要调工具"（tool_calls 非空）。calls 是 (工具名, 参数字符串) 的元组。"""
    tcs = [
        SimpleNamespace(id=f"call-{i}", function=SimpleNamespace(name=n, arguments=a))
        for i, (n, a) in enumerate(calls)
    ]
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=tcs))]
    )


def _run(
    monkeypatch: pytest.MonkeyPatch, script: list[Any], **kwargs: Any
) -> tuple[dict[str, Any], FakeLLM]:
    llm = FakeLLM(script)
    monkeypatch.setattr(agent_mod, "get_llm", lambda: llm)
    return run_agent("测试问题", **kwargs), llm


# ======================================================================
# 【预习】5 条现在就是绿的
# ======================================================================
def test_direct_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    result, _ = _run(monkeypatch, [answer("你好")])
    assert result["answer"] == "你好"
    assert result["steps"] == 1
    assert result["retrieves"] == 0


def test_tool_call_then_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    result, llm = _run(monkeypatch, [wants(("now", "{}")), answer("现在是 12 点")])
    assert result["steps"] == 2
    # 第 2 次调用时，messages 里应该[2] assistant 的原样 tool_calls、[3] role=tool
    assistant = llm.seen[1][2]
    assert assistant["role"] == "assistant"
    assert assistant["tool_calls"][0]["function"]["name"] == "now"
    assert llm.seen[1][3]["role"] == "tool"
    assert llm.seen[1][3]["tool_call_id"] == "call-0"


def test_max_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    result, _ = _run(
        monkeypatch, [wants(("now", "{}"))], max_steps=1
    )
    assert "最大步数" in result["answer"]


def test_prompt_has_self_check() -> None:
    assert "自检" in SYSTEM_PROMPT
    assert "retrieve" in SYSTEM_PROMPT
    assert "最多" in SYSTEM_PROMPT
    assert "[1][2]" in SYSTEM_PROMPT


def test_guard_within_budget() -> None:
    assert retrieve_guard(0) is None
    assert retrieve_guard(2) is None


# ======================================================================
# 【A1】retrieve_guard 超过上限
# ======================================================================
def test_guard_over_budget_returns_error_json() -> None:
    rejected = retrieve_guard(3)
    assert rejected is not None
    data = json.loads(rejected)
    assert "error" in data
    assert "最多" in data["error"]


# ======================================================================
# 【集成】第 3 次 retrieve 被拒
# ======================================================================
def test_third_retrieve_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []

    def fake_call(name: str, args: str) -> str:
        called.append(name)
        return '{"hits": []}'

    monkeypatch.setattr(agent_mod, "call", fake_call)
    script = [
        wants(("retrieve", '{"query": "a"}')),
        wants(("retrieve", '{"query": "b"}')),
        wants(("retrieve", '{"query": "c"}')),
        answer("完成"),
    ]
    result, llm = _run(monkeypatch, script)

    assert called == ["retrieve", "retrieve"]  # 第 3 次没真去查
    tool_msgs = [m for m in llm.seen[-1] if m["role"] == "tool"]
    assert len(tool_msgs) == 3
    assert "error" in json.loads(tool_msgs[-1]["content"])
    assert result["retrieves"] == 3


def test_two_retrieves_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []

    def fake_call(name: str, args: str) -> str:
        called.append(name)
        return '{"hits": []}'

    monkeypatch.setattr(agent_mod, "call", fake_call)
    script = [
        wants(("retrieve", '{"query": "a"}')),
        wants(("retrieve", '{"query": "b"}')),
        answer("完成"),
    ]
    result, _ = _run(monkeypatch, script)

    assert called == ["retrieve", "retrieve"]
    assert result["retrieves"] == 2


def test_other_tools_not_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []

    def fake_call(name: str, args: str) -> str:
        called.append(name)
        return '{"ok": true}'

    monkeypatch.setattr(agent_mod, "call", fake_call)
    script = [
        wants(("now", "{}")),
        wants(("now", "{}")),
        wants(("now", "{}")),
        answer("完成"),
    ]
    result, _ = _run(monkeypatch, script)

    assert called == ["now", "now", "now"]  # now 不受检索预算限制
    assert result["retrieves"] == 0


def test_multiple_tool_calls_in_one_step(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []

    def fake_call(name: str, args: str) -> str:
        called.append(name)
        return '{"hits": []}'

    monkeypatch.setattr(agent_mod, "call", fake_call)
    script = [
        wants(("retrieve", '{"query": "a"}'), ("now", "{}")),
        answer("完成"),
    ]
    result, _ = _run(monkeypatch, script)

    assert called == ["retrieve", "now"]
    assert result["retrieves"] == 1
