"""Day 10 练习：自己写一个 ReAct 循环（W3 第一天 · 第 1 遍）

跑法：
    uv run pytest tests/test_react.py -q     # 只跑今天这 22 条（**全离线，不花钱**）
    uv run pytest -q                         # 全量：写完应该是 235 passed
    uv run python scripts/react.py           # demo：用假模型跑一遍完整循环

今天写的是**整个项目的心脏**：86 行那个 `agent.py` 的等价物。
第 1 遍（今天）：可以对着 `src/agent/agent.py` 看。
第 2 遍（12/13）：合上它，从零重写 —— 那才是 M2 的验收。

3 个 TODO：

    起点（骨架原样，3 条测试自带就绿）                      213 → 216
    A 组 call_tool()：执行工具 + 异常兜底                     216 → 222
    B 组 循环：assistant 回填 + 执行 + tool 回填              222 → 235

C++ 对照：
    回调 / 接口（virtual）         → 今天用"传一个函数进来"（依赖注入）
    switch 分发                    → dict 查表 `TOOLS[name]`
    异常吞掉再返回错误码            → try/except 包成 {"error": ...} 字符串

三条重点：
    1. **模型只"点菜"，执行永远是你的代码**（Day 9 学的）。所以工具抛异常不能炸掉 agent，
       要包成一行错误文本回填给模型，让它自己重试或换路。
    2. **assistant 那条消息必须原样回填**（含 `tool_calls`），否则模型看不到自己发起过调用，
       会**重复调同一个工具**——而且不报错，表现为"莫名其妙多转几圈"。
    3. **`tool_call_id` 必须对上**：每句 tool 结果都要带发起它的那个 id，模型靠它配对。

"看起来像报错其实正常"：骨架状态下 ruff 会报 `json` 未使用（A1 还没填），
填完 A1 自动消失 —— 全绿后应该是 0 error。
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

SYSTEM_PROMPT = """你是一个严谨的助手。规则：
1. 涉及事实、数字、时间的问题，必须先调用工具，不要凭记忆回答。
2. 检索不到就明确说"资料中没有找到"，绝不编造。
3. 用中文回答，简洁。"""


# ======================================================================
# 已写好：消息的数据结构（真实项目里这是 openai SDK 的对象）
# ======================================================================
@dataclass
class ToolCall:
    """模型提出的一次"工具调用请求"。"""

    id: str
    """调用 id。回填结果时要带上，模型靠它对号。"""

    name: str
    """要调的函数名，例如 "calculator"。"""

    arguments: str
    """参数，**JSON 字符串**（不是 dict！），例如 '{"expression": "1+1"}'。"""


@dataclass
class Message:
    """一轮模型回复。要么有 content（最终答案），要么有 tool_calls（要工具）。"""

    content: str | None = None
    tool_calls: list[ToolCall] | None = None


# 今天用假模型跑测试：ask 是一个"输入 messages，输出 Message"的函数。
# 真实项目里它是 `llm.chat(...)` 外面包一层；测试里我们用脚本化的假函数（见测试文件）。
Ask = Callable[[list[dict[str, Any]], list[dict[str, Any]]], Message]


# ======================================================================
# 已写好：两个工具（真的能用，不依赖网络）
# ======================================================================
def _now() -> str:
    """返回一个固定的假时间（真项目里会读系统时钟，测试里固定才可断言）。"""
    return "2026-12-08 19:00:00"


def _calculator(expression: str) -> str:
    """只做加减乘除的极简计算器（真项目用 ast 白名单，见 builtin.py）。"""
    allowed = set("0123456789+-*/(). ")
    if not set(expression) <= allowed:
        raise ValueError(f"表达式里有不允许的字符：{expression!r}")
    return str(eval(expression))  # noqa: S307 —— 只因为上面已经白名单校验过


# ======================================================================
# 已写好：工具清单（= 告诉模型"菜单上有什么"）
# ======================================================================
TOOLS: dict[str, Callable[..., str]] = {
    "now": _now,
    "calculator": _calculator,
}


def tool_specs() -> list[dict[str, Any]]:
    """把工具清单转成模型能看的格式（真项目里用 pydantic 自动生成，见 Day 7）。"""
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": (func.__doc__ or "").strip(),
                "parameters": {"type": "object", "properties": {}},
            },
        }
        for name, func in TOOLS.items()
    ]


# ======================================================================
# A 组：执行一次工具调用（**永远不抛异常**）
# ======================================================================
def call_tool(name: str, arguments: str) -> str:
    """执行模型要求的工具，永远返回字符串，永远不抛异常。

    要求：
    1. 工具名不在 TOOLS 里 → 返回 `{"error": "未知工具: xxx"}`
    2. `arguments` 是 JSON 字符串 → 用 `json.loads` 解析成 dict，再 `**dict` 传进去
    3. JSON 解析失败 / 工具本身抛异常 → 返回 `{"error": "..."}`
    4. 成功 → 返回工具的结果字符串

    为什么不能抛异常：工具失败是**可预期的**（参数错、服务挂了），
    抛出去会让整个 agent 崩；包成错误字符串回给模型，它自己会决定重试还是换路。
    这是本项目 `tools/base.py` 里写明的设计决策。

    提示（约 8 行）：
        func = TOOLS.get(name)
        if func is None:
            return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)
        try:
            args = json.loads(arguments or "{}")
            return func(**args)
        except Exception as e:
            return json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False)

    注意最后那个 `except Exception`：不要写裸 `except:`（Day 4 学的，会吞 Ctrl+C）。
    """
    # TODO(你·A1): 约 8 行
    func = TOOLS.get(name)                    # ← 1. 拿函数（查不到给 None）
    if func is None:                         # ← 2. 判空
        return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)

    try:                                      # ← 3. 包住"可能炸"的两步
        args = json.loads(arguments or "{}")    # ← 4. 字符串 → dict
        return func(**args)                  # ← 5. 解包成关键字参数
    except Exception as e:                    # ← 6. 炸了也返回字符串，不抛出去
        return json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False)


# ======================================================================
# B 组：ReAct 主循环
# ======================================================================
def run_agent(
    ask: Ask,
    question: str,
    max_steps: int = 8,
) -> dict[str, Any]:
    """跑一次完整的 ReAct 循环，返回 {"answer": str, "steps": int}。

    流程（第 1 步到第 max_steps 步）：
        ① 把 messages + 工具清单交给模型 → 拿到一条 Message
        ② 如果 Message 有 tool_calls：
             - 先把这条 assistant 消息**原样**追加回 messages（含 tool_calls）
             - 再逐个执行工具，把结果以 {"role": "tool", "tool_call_id": ..., "content": ...} 追加
             - 进入下一轮（continue）
        ③ 如果 Message 没有 tool_calls：它就是最终答案，返回它

    提示（B 组两段，共约 18 行）：

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ]
        tools = tool_specs()

        for step in range(1, max_steps + 1):
            msg = ask(messages, tools)
            if not msg.tool_calls:
                return {"answer": msg.content or "", "steps": step}

            # —— B1：把 assistant 消息原样回填（含 tool_calls）——
            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.name, "arguments": tc.arguments}}
                    for tc in msg.tool_calls
                ],
            })

            # —— B2：逐个执行，结果以 role="tool" 回填 ——
            for tc in msg.tool_calls:
                result = call_tool(tc.name, tc.arguments)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                })

        return {"answer": f"达到最大步数 {max_steps} 仍未得出结论", "steps": max_steps}

    最容易漏的两个点：
        * `messages.append` 的 assistant 消息里**必须**带 tool_calls —— 少了就死循环。
        * tool 消息里的 `tool_call_id` 必须是 `tc.id` —— 对不上真实 API 会 400。
    """
    # TODO(你·B1): 初始化 messages + 循环 + assistant 回填（约 14 行）
    # TODO(你·B2): 执行工具 + tool 回填（约 6 行）
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    tools = tool_specs()

    for step in range(1, max_steps + 1):
        msg = ask(messages, tools)
        if not msg.tool_calls:
            return {"answer": msg.content or "", "steps": step}

        # —— B1：把 assistant 消息原样回填（含 tool_calls）——
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.name, "arguments": tc.arguments}}
                for tc in msg.tool_calls
            ],
        })

        # —— B2：逐个执行，结果以 role="tool" 回填 ——
        for tc in msg.tool_calls:
            result = call_tool(tc.name, tc.arguments)
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": result,
            })

    return {"answer": f"达到最大步数 {max_steps} 仍未得出结论", "steps": max_steps}




# ======================================================================
# demo：用一个"脚本化的假模型"跑完整循环（不花钱、不出网）
# ======================================================================
def demo() -> None:
    replies = [
        # 第 1 轮：模型要求调 calculator
        Message(
            tool_calls=[
                ToolCall(
                    id="c1", name="calculator", arguments='{"expression": "(23*47)+100"}'
                )
            ]
        ),
        # 第 2 轮：模型拿到结果，给出答案
        Message(content="(23×47)+100 = 1181"),
    ]

    def fake_ask(messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Message:
        print(f"  [假模型] 收到 {len(messages)} 条消息，还有 {len(replies)} 条剧本没用")
        return replies.pop(0)

    print("=" * 72)
    print("用假模型跑一次完整 ReAct：问 '算一下 (23*47)+100'")
    result = run_agent(fake_ask, "算一下 (23*47)+100")
    print(f"  结果 = {result}")
    # 【预期】{'answer': '(23×47)+100 = 1181', 'steps': 2}

    print("=" * 72)
    print("不需要工具时：一次就返回")
    once = [Message(content="你好，有什么可以帮你？")]

    def fake_ask_once(messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Message:
        return once.pop(0)

    print(f"  结果 = {run_agent(fake_ask_once, '你好')}")
    # 【预期】{'answer': '你好，有什么可以帮你？', 'steps': 1}


# ======================================================================
# 自测题（不看上面注释能答出来，今天就算过）
#   1. 为什么必须把 assistant 消息（含 tool_calls）回填？不回填会怎样？
#   2. 工具抛异常时，为什么返回错误字符串而不是抛出去？
#   3. 如果模型连续 8 轮都在要工具，会发生什么？这个保护叫什么？
# ======================================================================


if __name__ == "__main__":
    demo()
