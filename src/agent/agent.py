"""ReAct 循环 —— 整个项目的核心。

结构只有三步，循环往复：
    1. 把 messages + 工具 schema 发给模型
    2. 模型要么直接回答（tool_calls 为空），要么要求调工具（tool_calls 非空）
    3. 要调工具 → 执行 → 把结果作为 role="tool" 的消息追加回 messages → 回到 1

W5 改造①「自检 + 重检索」：
    检索一次不一定够。现在让**模型自己判断**：片段不够回答时，改写 query
    再调 retrieve（prompt 里写清楚）。代码只做兜底——设个上限
    `settings.max_retrieves`，超过就拒绝，防止它一直查下去。
"""

from __future__ import annotations

import json
from typing import Any

from loguru import logger

from agent.config import settings
from agent.llm import get_llm
from agent.tools import all_schemas, call

SYSTEM_PROMPT = f"""你是一个严谨的研究助手。规则：
1. 涉及事实、数字、时间的问题，必须先调用工具，不要凭记忆回答。
2. 调用 retrieve 后先自检：返回的片段能不能回答这个问题？
   - 能 → 直接作答，标注来源编号 [1][2]。
   - 不能 → 改写 query 再调 retrieve（同一问题最多 {settings.max_retrieves} 次）。
   - 还是不够 → 明确说"资料中没有找到"，绝不编造。
3. 回答中的每个事实都要标注来源编号，例如 [1][2]。
4. 用中文回答，简洁，不要复述题目。"""


def retrieve_guard(retrieve_calls: int) -> str | None:
    """检索次数超上限时返回给模型的提示串；没超上限返回 None。

    提示（约 8 行）：
        if retrieve_calls <= settings.max_retrieves:
            return None
        return json.dumps(
            {
                "error": f"本次问题最多检索 {settings.max_retrieves} 次，"
                "请基于已有片段回答，或说明资料中没有找到。"
            },
            ensure_ascii=False,
        )

    解释：
        prompt 里已经要求模型"最多查 2 次"，但模型不一定遵守。
        这里再加一道**硬约束**（超过就拒绝执行），是"兜底"不是"主逻辑"。
    """
    # TODO(你·A1): 约 4 行
    raise NotImplementedError("A1: 还没写 retrieve_guard")


def run_agent(
    question: str,
    max_steps: int | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    """跑完一次 ReAct，返回 {'answer', 'steps', 'usage', 'retrieves'}。"""
    llm = get_llm()
    limit = max_steps or settings.max_steps
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    tools = all_schemas()
    retrieve_calls = 0  # 本次问题已经检索了几次（自检重检索的计数）

    for step in range(1, limit + 1):
        resp = llm.chat(messages, tools=tools)
        msg = resp.choices[0].message

        # --- 分支 A：模型要调工具 ---
        if msg.tool_calls:
            # 关键：assistant 这条消息必须原样追加回去（含 tool_calls），
            # 否则下一轮模型看不到自己发起过调用，会重复调用同一个工具。
            messages.append(
                {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in msg.tool_calls
                    ],
                }
            )

            for tc in msg.tool_calls:
                name = tc.function.name
                if verbose:
                    logger.info(f"[step {step}] 调用 {name}({tc.function.arguments})")

                rejected = None
                if name == "retrieve":
                    retrieve_calls += 1
                    rejected = retrieve_guard(retrieve_calls)

                result = (
                    rejected if rejected is not None else call(name, tc.function.arguments)
                )
                if verbose:
                    logger.info(f"[step {step}] 返回 {result[:200]}")
                messages.append(
                    {"role": "tool", "tool_call_id": tc.id, "content": result}
                )
            continue

        # --- 分支 B：模型给出最终回答 ---
        return {
            "answer": msg.content or "",
            "steps": step,
            "usage": str(llm.usage),
            "retrieves": retrieve_calls,
        }

    return {
        "answer": f"达到最大步数 {limit} 仍未得出结论，建议拆小问题。",
        "steps": limit,
        "usage": str(llm.usage),
        "retrieves": retrieve_calls,
    }
