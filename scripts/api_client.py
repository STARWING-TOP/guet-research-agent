"""Day 9 练习：自己写一个 DeepSeek 客户端（M1 里程碑）

跑法：
    uv run pytest tests/test_api_client.py -q     # 只跑今天这 20 条（**不花一分钱**）
    uv run pytest -q                              # 全量：写完应该是 188 passed
    uv run python scripts/api_client.py           # demo：真调一次 API（约 ¥0.002）

今天最重要的一点：**测试不打真 API**。
用 httpx.MockTransport 拦在传输层，返回预先写好的假 JSON / 假 SSE —— 这叫 mock。
好处：不花钱、不需要网络、结果稳定（真实的模型每次回答都不一样，没法断言）。

3 个 TODO：

    起点（骨架原样，3 条测试自带就绿）                      168 → 171
    A 组 chat()：非流式，返回字符串                          171 → 176
    B 组 stream_chat()：流式生成器                          176 → 182
    C 组 estimate_cost()：按 token 算钱                      182 → 188

C++ 对照：
    手写 HTTP + JSON 解析        → openai SDK 一行 chat.completions.create
    回调函数收数据块              → Python 生成器 yield（Day 5 学的）
    单元测试里打桩（gmock）        → httpx.MockTransport 注入假响应

三条重点：
    1. **客户端要能注入 http_client**：这是可测试性的关键。真实跑用默认值，测试时注入假的。
    2. **`chat()` 返回字符串，`stream_chat()` 返回生成器**：前者"等完再给"，后者"要一块给一块"。
    3. **`delta.content` 可能为空**：流式最后一个带 usage 的 chunk 没有内容，必须判空。
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

# 项目依赖里的 HTTP 库。这里用它是为了 httpx.MockTransport（造假如响应）。
import httpx

# 官方 SDK。DeepSeek 接口与之兼容，改 base_url 即可。
from openai import OpenAI

# DeepSeek 官网价目（元 / 百万 token）。价格会变，以官网为准。
PRICE_INPUT_PER_M = 2.0
PRICE_OUTPUT_PER_M = 8.0

DEFAULT_MODEL = "deepseek-chat"


# ======================================================================
# 已写好：造客户端（注意 http_client 参数 —— 那是测试的注入点）
# ======================================================================
def make_client(
    api_key: str,
    base_url: str = "https://api.deepseek.com",
    http_client: httpx.Client | None = None,
) -> OpenAI:
    """造一个 OpenAI 兼容客户端。

    http_client 传 None 时，SDK 自己建真实的 HTTP 连接（正常跑用这个）。
    测试时传一个"假"的 httpx.Client（MockTransport），请求就被拦下来了，不会出网。
    """
    return OpenAI(api_key=api_key, base_url=base_url, http_client=http_client)


# ======================================================================
# A 组：非流式
# ======================================================================
def chat(
    client: OpenAI,
    messages: list[dict[str, Any]],
    model: str = DEFAULT_MODEL,
) -> str:
    """发一次请求，**等全部生成完**，返回回答文本。

    例：
        chat(client, [{"role": "user", "content": "你好"}]) -> "你好！有什么可以帮你？"

    提示（约 6 行）：
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
        )
        return resp.choices[0].message.content or ""

    逐行解释：
        client.chat.completions.create(...)   → 发 POST /chat/completions，返回完整响应对象
        model=model                            → 用哪个模型
        messages=messages                      → 整个对话历史（不是一句话）
        resp.choices[0]                        → 候选回答列表的第一个（默认只有一个）
        .message.content                       → 文本内容，可能是 None
        or ""                                  → None 兜底成空字符串（类型注解要求返回 str）
    """
    # TODO(你·A1): 约 6 行
    resp=client.chat.completions.create(
        model=model,
        messages=messages,
    )
    return resp.choices[0].message.content or""


# ======================================================================
# B 组：流式
# ======================================================================
def stream_chat(
    client: OpenAI,
    messages: list[dict[str, Any]],
    model: str = DEFAULT_MODEL,
) -> Iterator[str]:
    """流式请求，**逐块** yield 文本片段。

    例：
        list(stream_chat(client, msgs))  -> ["你", "好", "！"]
        "".join(stream_chat(client, msgs)) -> "你好！"

    提示（约 5 行）：
        stream = client.chat.completions.create(
            model=model, messages=messages, stream=True
        )
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    逐行解释：
        stream=True                         → 返回的不是完整响应，而是一个"迭代器"
        for chunk in stream                 → 每生成一小块就吐一个 chunk
        chunk.choices                       → 有的 chunk 是空的（比如最后一个带 usage 的），
        且 chunk.choices[0].delta.content   → 所以要判空，否则 IndexError / None
        .delta.content                      → "这一块新增的文字"

    为什么返回生成器而不是 list：调用方可能只想取前几块（比如提前判断意图），
    返回生成器才能"要多少算多少"。这是 Day 5 学的惰性求值的实际用途。
    """
    # TODO(你·B1): 约 5 行
    stream = client.chat.completions.create(
        model=model, messages=messages, stream=True
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content
   

# ======================================================================
# C 组：算钱
# ======================================================================
def estimate_cost(prompt_tokens: int, completion_tokens: int) -> float:
    """按 DeepSeek 价目估算一次调用的成本（单位：元）。

    例：
        estimate_cost(1_000_000, 0)  -> 2.0      （输入 2 元/百万）
        estimate_cost(0, 1_000_000)  -> 8.0      （输出 8 元/百万）
        estimate_cost(9, 1)          -> 0.000026

    提示（2 行）：
        return (prompt_tokens / 1_000_000 * PRICE_INPUT_PER_M
                + completion_tokens / 1_000_000 * PRICE_OUTPUT_PER_M)

    注意：两个方向**单价不同**（输出贵 4 倍），所以必须分开算再加总。
    为什么要除以 1_000_000：官网是按"百万 token"报价的。
    """
    # TODO(你·C1): 2 行
    return (prompt_tokens / 1_000_000 * PRICE_INPUT_PER_M
                    + completion_tokens / 1_000_000 * PRICE_OUTPUT_PER_M)
    
    


# ======================================================================
# demo：真调一次 API（只有这一段会花钱，测试完全不会走这里）
# ======================================================================
def _load_env(path: Path) -> dict[str, str]:
    """把 .env 读成字典（Day 1 的 parse_env 精简版）。"""
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        result[key.strip()] = value.strip().strip("\"'")
    return result


def demo() -> None:
    env_file = Path(__file__).resolve().parents[1] / ".env"
    env = _load_env(env_file)
    client = make_client(env["DEEPSEEK_API_KEY"], env.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"))

    print("=" * 72)
    print("1) 非流式：一次拿完整回答")
    answer = chat(client, [{"role": "user", "content": "用一句话说明什么是 RAG。"}])
    print(f"   {answer}")

    print("=" * 72)
    print("2) 流式：逐块打印（打字机效果）")
    print("   ", end="", flush=True)
    for piece in stream_chat(client, [{"role": "user", "content": "从 1 数到 5，用逗号隔开。"}]):
        print(piece, end="", flush=True)
    print()

    print("=" * 72)
    print("3) 算钱：假设这次用了 25 输入 + 13 输出 token")
    print(f"   ¥{estimate_cost(25, 13):.6f}")


# ======================================================================
# 自测题（不看上面注释能答出来，M1 就算过）
#   1. 为什么测试要用 httpx.MockTransport，而不是真调 API？
#   2. chat() 返回 str，stream_chat() 返回生成器，为什么要不一样？
#   3. 流式循环里为什么必须判 `chunk.choices and chunk.choices[0].delta.content`？
# ======================================================================


if __name__ == "__main__":
    sys.exit(demo() or 0)
