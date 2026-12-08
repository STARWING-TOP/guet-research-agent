"""Day 10 练习的测试：ReAct 循环（**全离线**，用脚本化的假模型）

跑法：uv run pytest tests/test_react.py -q

核心技巧：把"模型"做成一个可注入的函数（`ask`），测试里给它一份**剧本**——
第 1 次调用返回"要工具"，第 2 次返回"最终答案"。这样循环的每一步都可断言，
而且不花钱、不出网、结果稳定。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from react import (  # noqa: E402
    TOOLS,
    Message,
    ToolCall,
    call_tool,
    run_agent,
    tool_specs,
)


class ScriptedLLM:
    """假模型：按剧本依次返回 Message，并记录每次收到的 messages（快照）。"""

    def __init__(self, script: list[Message]) -> None:
        self.script = list(script)
        self.seen: list[list[dict[str, Any]]] = []

    def __call__(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Message:
        # 深拷贝快照：否则后面循环再 append，已记录的内容会被改掉
        self.seen.append(json.loads(json.dumps(messages, ensure_ascii=False)))
        if not self.script:
            raise AssertionError("剧本用完了：说明循环比预期多跑了一轮")
        return self.script.pop(0)


def answer(text: str) -> Message:
    return Message(content=text)


def wants(*calls: ToolCall) -> Message:
    return Message(content=None, tool_calls=list(calls))


# ======================================================================
# 【预习】三条现在就是绿的
# ======================================================================
def test_tools_registry_has_two_tools() -> None:
    assert set(TOOLS) == {"now", "calculator"}


def test_tool_specs_shape() -> None:
    specs = tool_specs()
    assert len(specs) == 2
    for s in specs:
        assert s["type"] == "function"
        assert "name" in s["function"]


def test_dataclasses_are_constructible() -> None:
    tc = ToolCall(id="1", name="now", arguments="{}")
    msg = Message(content=None, tool_calls=[tc])
    assert msg.tool_calls == [tc]
    assert msg.content is None


# ======================================================================
# A 组：call_tool（永远是字符串，永远不抛）
# ======================================================================
def test_call_tool_now() -> None:
    assert call_tool("now", "{}") == "2026-12-08 19:00:00"


def test_call_tool_calculator() -> None:
    assert call_tool("calculator", '{"expression": "(23*47)+100"}') == "1181"


def test_call_tool_unknown_name() -> None:
    out = call_tool("rm_rf", "{}")
    data = json.loads(out)
    assert "error" in data
    assert "rm_rf" in data["error"]


def test_call_tool_bad_json_returns_error() -> None:
    out = call_tool("calculator", "{这不是 json")
    assert "error" in json.loads(out)


def test_call_tool_tool_raises_returns_error() -> None:
    # calculator 收到非法字符会抛 ValueError，但 call_tool 必须吞掉并返回错误串
    out = call_tool("calculator", '{"expression": "__import__(\'os\')"}')
    assert "error" in json.loads(out)


def test_call_tool_empty_arguments_means_empty_dict() -> None:
    # now() 不需要参数，模型可能传空串
    assert call_tool("now", "") == "2026-12-08 19:00:00"


# ======================================================================
# B 组：run_agent 主循环
# ======================================================================
def test_no_tool_call_returns_immediately() -> None:
    llm = ScriptedLLM([answer("你好")])
    result = run_agent(llm, "你好")
    assert result == {"answer": "你好", "steps": 1}


def test_single_tool_then_answer() -> None:
    llm = ScriptedLLM(
        [
            wants(ToolCall(id="c1", name="calculator", arguments='{"expression": "1+1"}')),
            answer("答案是 2"),
        ]
    )
    result = run_agent(llm, "1+1 等于几")
    assert result == {"answer": "答案是 2", "steps": 2}


def test_two_tools_in_sequence() -> None:
    llm = ScriptedLLM(
        [
            wants(ToolCall(id="c1", name="now", arguments="{}")),
            wants(ToolCall(id="c2", name="calculator", arguments='{"expression": "2*3"}')),
            answer("6"),
        ]
    )
    assert run_agent(llm, "现在几点，2*3 是多少")["steps"] == 3


def test_multiple_tool_calls_in_one_turn() -> None:
    """模型一轮要两个工具：两个都要执行，各自回填。"""
    llm = ScriptedLLM(
        [
            wants(
                ToolCall(id="c1", name="now", arguments="{}"),
                ToolCall(id="c2", name="calculator", arguments='{"expression": "2*3"}'),
            ),
            answer("ok"),
        ]
    )
    result = run_agent(llm, "两件事一起问")
    assert result["steps"] == 2
    # 第 2 轮应该能看到两条 tool 结果
    tool_msgs = [m for m in llm.seen[1] if m["role"] == "tool"]
    assert len(tool_msgs) == 2
    assert {m["tool_call_id"] for m in tool_msgs} == {"c1", "c2"}


def test_messages_start_with_system_and_user() -> None:
    llm = ScriptedLLM([answer("hi")])
    run_agent(llm, "问题")
    first = llm.seen[0]
    assert first[0]["role"] == "system"
    assert first[1] == {"role": "user", "content": "问题"}


def test_assistant_tool_calls_are_echoed_back() -> None:
    """最关键的一条：assistant 消息必须原样回填（含 tool_calls），否则会死循环。"""
    llm = ScriptedLLM(
        [
            wants(ToolCall(id="c1", name="now", arguments="{}")),
            answer("done"),
        ]
    )
    run_agent(llm, "几点")
    second_round = llm.seen[1]
    assistant = [m for m in second_round if m["role"] == "assistant"]
    assert len(assistant) == 1, "assistant 消息没有回填"
    assert assistant[0]["tool_calls"][0]["id"] == "c1"
    assert assistant[0]["tool_calls"][0]["function"]["name"] == "now"


def test_tool_message_has_matching_id_and_content() -> None:
    llm = ScriptedLLM(
        [
            wants(ToolCall(id="abc", name="calculator", arguments='{"expression": "1+1"}')),
            answer("2"),
        ]
    )
    run_agent(llm, "1+1")
    tool_msg = [m for m in llm.seen[1] if m["role"] == "tool"][0]
    assert tool_msg["tool_call_id"] == "abc"
    assert tool_msg["content"] == "2"


def test_unknown_tool_error_is_fed_back_to_model() -> None:
    """工具名不存在时，模型应该收到错误文本（而不是 agent 崩掉）。"""
    llm = ScriptedLLM(
        [
            wants(ToolCall(id="c1", name="not_exist", arguments="{}")),
            answer("那我换个办法"),
        ]
    )
    result = run_agent(llm, "用不存在的工具")
    assert result["answer"] == "那我换个办法"
    tool_msg = [m for m in llm.seen[1] if m["role"] == "tool"][0]
    assert "error" in tool_msg["content"]


def test_max_steps_guard() -> None:
    """模型一直要工具时，到 max_steps 就停，并给出提示。"""
    script = [wants(ToolCall(id=f"c{i}", name="now", arguments="{}")) for i in range(3)]
    llm = ScriptedLLM(script)
    result = run_agent(llm, "永远不要工具", max_steps=3)
    assert result["steps"] == 3
    assert "最大步数" in result["answer"]
    assert len(llm.seen) == 3


def test_max_steps_one_means_no_retry() -> None:
    llm = ScriptedLLM([wants(ToolCall(id="c1", name="now", arguments="{}"))])
    result = run_agent(llm, "q", max_steps=1)
    assert result["steps"] == 1
    assert "最大步数" in result["answer"]


def test_empty_content_becomes_empty_string() -> None:
    """模型返回 content=None（只有 tool_calls 时常见），最终答案要兜底成空串。"""
    llm = ScriptedLLM([Message(content=None)])
    assert run_agent(llm, "q")["answer"] == ""


def test_does_not_mutate_tools_dict() -> None:
    before = dict(TOOLS)
    llm = ScriptedLLM([answer("ok")])
    run_agent(llm, "q")
    assert TOOLS == before


def test_tool_errors_never_escape() -> None:
    """整条链路：工具炸了，agent 也不能炸。"""
    llm = ScriptedLLM(
        [
            wants(ToolCall(id="c1", name="calculator", arguments='{"expression": "bad!"}')),
            answer("抱歉，算不了"),
        ]
    )
    result = run_agent(llm, "bad!")
    assert result["answer"] == "抱歉，算不了"
