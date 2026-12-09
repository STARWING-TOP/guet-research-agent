# 第二周清单（W2 · 12/02–12/06，5 天压缩版）

> W1 的「学」清单在 `docs/week1.md`（含知识点 → 教学日对照表）。
> 本周压缩原因：12/01 补做 Day 6，所以 W2 只有 5 天；补课里 7 小时挪到了 W3。
> 逐日细节见 `F:\Projects\personal-plan\roadmap.md` §4。

---

## 0. 垂域已定（2026-12-08）

**方向：开源项目文档 + issue 问答**（"给开发者的助手"）

| 项 | 内容 |
|---|---|
| 语料 | GitHub 上成熟项目的 docs（Markdown）+ issue（问答对） |
| 候选项目 | **Chroma**（首选，W4 就在用）/ **LangGraph**（备选，JD 点名词） |
| 为什么选它 | 语料 0 成本、Markdown 干净、issue 天然是问答对、面试官自己就是用户 |
| 评测集 | issue 标题 → 官方回复，可造 20 条；再加 5 条"中文问英文文档"的跨语言题 |
| 红线 | 只取公开内容；不含任何个人信息；不写爬虫批量抓（git clone / 官方 zip 即可） |

> 决策依据：`F:\Projects\personal-plan\roadmap.md` §待决事项 + 2026-12-08 的讨论。
> 换垂域只换 `data/`，代码不动（管线与垂域解耦）。

---

## Day 7 · pydantic v2 + typing 注解（12/02 三）

**读**（共 45 分钟，按「查+试」节奏，不要通读）：

| # | 材料 | 具体读哪部分 | 时长 | 读完要能答 |
|---|---|---|---|---|
| 1 | 本仓库外：`F:\Projects\python-playground\notes\day7-pydantic.md` | **§1–§6**（为什么需要 / BaseModel / Field / 三个入口 / 错误结构 / Schema） | 20 min | 为什么用 pydantic 而不是手写 if 校验 |
| 2 | [中文文档·模型](https://pydantic.org.cn/docs/validation/latest/concepts/models/) | 「基本模型用法」「数据转换」「错误处理」「嵌套模型」四段 | 8 min | 字段怎么声明、默认值怎么给、`loc` 为什么是元组 |
| 3 | [中文文档·字段](https://pydantic.org.cn/docs/validation/latest/concepts/fields/) | 只看 `Field()` 的参数：`default` / `default_factory` / `description` / `alias` / 约束类 | 7 min | `default_factory` 什么时候**必须**用 |
| 4 | [中文文档·转换对照表](https://pydantic.org.cn/docs/validation/latest/concepts/conversion_table/) | 整张表扫一眼（重点：`str → int`、`float → int` 的规则） | 5 min | `"5.5"` 转成 int 会不会成功 |
| 5 | [中文文档·验证错误](https://pydantic.org.cn/docs/validation/latest/errors/validation_errors/) | 「错误详情」里 `loc` / `msg` / `type` / `ctx` 的例子 | 5 min | 一条错误里哪几个字段最有用 |
| 6 | 项目源码（读，不改） | `src/agent/tools/base.py` 的 `Tool.run()`、`builtin.py` 的两个参数模型、`config.py` 的 `Settings` | 5 min | 项目里已经在用 pydantic 的哪三个地方 |

> **本轮不读**：`@field_validator`（自定义校验）、`model_validator`、`computed_field`、
> 泛型模型、`RootModel`、`model_construct` —— W3 之后用到再回来查。
> 廖雪峰教程里没有 pydantic；「错误处理」「使用 @property」两节想复习各 3 分钟即可。

**学**
- `BaseModel`：字段 = 带类型注解的类属性；构造即校验；自动**无损**类型转换
- `Field`：`min_length/max_length/pattern/ge/gt/le/lt/default/default_factory/description/alias`
- `default` vs `default_factory`（可变默认值陷阱的 pydantic 版）
- 三个校验入口：构造 / `model_validate(dict)` / **`model_validate_json(str)`**
- 三个导出：`model_dump()` / `model_dump_json()` / `model_json_schema()`
- `ValidationError`：`e.errors()` 的 `loc / msg / type / input / ctx`；
  **`loc` 是元组、可能为空**（整段 JSON 错时 → 兜底 `(root)`）
- `extra="ignore"`（默认）vs `extra="forbid"`
  → 配置文件用 `forbid`，工具参数用默认 `ignore`
- typing 速览：`X | None`、`list[X]`、`dict[str, X]`、`Literal[...]`、`type[X]`、`Callable[..., Any]`
- 和 `dataclass` / C++ `struct` 的分工：**纯数据用 dataclass，外部输入用 BaseModel**

**写**：`scripts/models.py`（5 个 TODO）
1. `SearchArgs`：3 个字段（`query` 2–100 字符、`top_k` 1–20 默认 5、`scope` 三选一）
2. `CalcArgs`：`expression` 至少 1 字符
3. `format_errors()`：把 `e.errors()` 压成一行 `字段: 原因; 字段: 原因`，空 loc 用 `(root)`
4. `validate_args()`：`model_validate_json(raw or "{}")`，失败返回 `(None, 说明)` 不抛异常
5. `function_schema()`：拼成 OpenAI function calling 的 `{"type":"function", ...}`

**自测**
- 为什么说"模型是唯一事实来源"？改一个参数要动几处？
- `Field(ge=1, le=20)` 除了校验，还产生了什么副作用？
- 校验失败时，为什么不能把 `ValidationError` 直接抛给上层？

**坑**：`loc` 是元组不是字符串；空 `loc` 不兜底会输出 `": Invalid JSON..."`；
`model_validate` 吃字符串会 `TypeError`。

**commit**：`day7: pydantic 参数模型 + 校验外壳 + schema 生成`

---

## Day 8 · asyncio 基础（12/05 五）

> **压缩说明**：原计划 asyncio 占两天（12/03+12/04），因补 Day 6/7 顺延，合并为一天。
> 砍掉：`Semaphore` 并发限制、`CancelledError`、`gather(return_exceptions=True)` 的细节
> —— W6 做流式 Web 撞到再补。

**读**（共 40 分钟）：

| # | 材料 | 读哪部分 | 时长 | 读完要能答 |
|---|---|---|---|---|
| 1 | `F:\Projects\python-playground\topics\t12_asyncio_minimal.py` | **直接跑 + 读**（5 个实验，带耗时打印） | 20 min | 为什么顺序 await 是 0.6s、gather 是 0.2s |
| 2 | [Python 官方文档·协程与任务](https://docs.python.org/zh-cn/3/library/asyncio-task.html) | 「可等待对象」「运行协程」「并发运行任务」「超时」四小节 | 15 min | `create_task` 和 `gather` 的区别 |
| 3 | 项目源码（只读） | `src/agent/llm.py` 里的重试与超时怎么写的 | 5 min | 现在为什么是同步的、W3 要怎么改 |

本例**不读**：`asyncio.Queue`、`Semaphore`、`TaskGroup`、`uvloop`、`子进程`。

**学**
- 协程对象 ≠ 结果：`f()` 只造对象，`asyncio.run(f())` / `await f()` 才执行
- 事件循环：单线程，靠 `await` 让出控制权来"同时"跑多个协程
- **`async def` 不自动并发**：顺序 `await` 仍然是串行，耗时相加
- `asyncio.gather(*coros)`：一次性挂上去一起等；**返回顺序 = 传入顺序**
- `asyncio.create_task(coro)`：先启动拿到 `Task` 句柄，之后再 await / cancel
- `asyncio.wait_for(coro, timeout=n)`：超时抛内置 `TimeoutError`（3.11+）
- `await asyncio.sleep()` vs `time.sleep()`：后者会卡死整个事件循环
- 为什么单线程能并发：I/O 等待时把控制权交回去，不是靠多线程

**写**：`scripts/aio.py`（4 个 TODO）
1. `fetch_sequential()`：顺序 `await`，3 行
2. `fetch_concurrent()`：`gather` + 解包，2 行
3. `fetch_with_timeout()`：`wait_for`，1 行
4. `fetch_as_tasks()`：`create_task` 列表 + `gather`，3 行

**自测**
- 写了 `async def`，两个请求就会自动并发吗？为什么？
- `gather` 返回的顺序是"完成顺序"还是"传入顺序"？
- 为什么不能在协程里用 `time.sleep()`？

**坑**：忘了 `await` → 拿到协程对象、函数体永不执行；`gather` 要 `*coros` 解包；
`asyncio.run()` 不能嵌套调用（已有事件循环时要用 `create_task`）。

**commit**：`day8: asyncio 并发与超时`

---

## Day 9 · 首次调 DeepSeek API（M1，12/06 六）

**读**（共 45 分钟）：

| # | 材料 | 读哪部分 | 时长 | 读完要能答 |
|---|---|---|---|---|
| 1 | `F:\Projects\python-playground\topics\t13_api_first_call.py` | **直接跑**（4 个实验，花约 ¥0.002） | 15 min | 三段：非流式、流式逐字、function calling 两轮 |
| 2 | `F:\Projects\python-playground\notes\day9-api.md` | **§3（function calling 两跳）必读**，§2 / §4 次之 | 20 min | 为什么必须把 assistant 消息回填 |
| 3 | 项目源码 `src/agent/agent.py`（86 行） | 找三处：`msg.tool_calls`、`messages.append`、`continue` | 10 min | 这 86 行和实验 3 的对应关系 |

**本例不读**：`openai` SDK 的 async 版本、`Responses API`、`assistant API`、微调。

**学**
- API = 一个函数：`(messages, tools) -> message`；**模型无状态**，每次全量发历史
- messages 四角色：`system` / `user` / `assistant` / `tool`
- function calling 两跳：模型只返回"调谁、什么参数"，**执行是你的代码**
- **必须**把 assistant 消息（含 `tool_calls`）原样回填，否则模型重复调用、死循环
- `arguments` 是 **JSON 字符串**，要 `json.loads`；`tool_call_id` 靠 `tc.id` 对号
- 流式：`stream=True` + `stream_options={"include_usage": True}`；
  看**首字延迟**（实测 0.17s）而不是总耗时（0.35s）
- 成本：输入 2 元/百万 token、输出 8 元/百万；一次 agent 任务 ≈ ¥0.003
- 为什么 `llm.py` 返回**原始对象**而不是字符串：上层要拿 `tool_calls` 做决策

**写**（明天早上）：`scripts/api_client.py`（3 个 TODO + 离线 mock 测试）
1. `chat(messages) -> str`：非流式，返回 content
2. `stream_chat(messages) -> Iterator[str]`：流式，yield 每一块（复用 Day 8 的生成器）
3. `estimate_cost(usage) -> float`：按单价算钱

> **测试不打真 API**：用 `httpx.MockTransport` 造假响应（补课清单第 4 项 mock 的第一次实战）。
> 真实调用只在 `demo()` 里跑一次。

**自测**
- 模型有"记忆"吗？多轮对话怎么实现？
- function calling 里谁执行了函数？
- 为什么把 assistant 的 `tool_calls` 塞回历史是必须的？

**坑**：`arguments` 当 dict 用 → `TypeError`；`tool_call_id` 对不上 → 400；
tool 的 `content` 给 dict → 400；流式忘加 `include_usage` → `usage` 是 None。

**commit**：`day9: DeepSeek 首次调用 + 流式 + function calling（M1）`

---

## Day 10 · 手写 ReAct 循环（第 1 遍，12/08 一 · W3 开始）

> W3 主线：hello-agents 1–4 章 + **ReAct 手写 2 遍**。今天是第 1 遍，**可以对着
> `src/agent/agent.py` 写**；12/13 的第 2 遍必须合上它从零写（那是 M2 的验收）。

**读**（共 45 分钟）：

| # | 材料 | 读哪部分 | 时长 | 读完要能答 |
|---|---|---|---|---|
| 1 | `F:\Projects\python-playground\notes\day10-react.md` | §1–§4（为什么要循环 / 四角色 / 两跳 / 回填） | 20 min | 为什么不回填 assistant 会死循环 |
| 2 | 项目源码 `src/agent/agent.py`（86 行） | 逐行读；重点第 42/47/50/74/77/80 行（循环、分支、两次回填、两个出口） | 15 min | 它为什么用 `if msg.tool_calls` + `continue`，而不是 `if not ...` |
| 3 | hello-agents 第 1–2 章（概述 + 大模型基础） | 只读概念，跳过代码 | 10 min | agent = 模型 + 循环 + 工具，三者缺一不可 |

**学**
- ReAct = **Reason + Act 交替**：想 → 调工具 → 看结果 → 再想 → 直到不再需要工具
- messages 四角色：`system` / `user` / `assistant` / `tool`；**模型无状态，每轮全量重发**
- 想一步的关键判断：`if not msg.tool_calls:` → 这就是最终答案
- **assistant 回填**（含 `tool_calls`）：不回填 → 模型看不到自己发起过调用 → 重复调 → 死循环且不报错
- **tool 回填**：`{"role": "tool", "tool_call_id": tc.id, "content": str}`，id 必须对上
- 工具执行**永远不抛异常**：包成 `{"error": ...}` 回给模型，它自己决定重试还是换路
- `max_steps` 兜底：模型一直要工具时强制停下，返回"建议拆小问题"
- 依赖注入：`ask(messages, tools) -> Message` 传进来，测试才能用假模型（Day 9 的 mock 思路）

**写**：`scripts/react.py`（3 个 TODO）
1. `call_tool(name, args)`：查表 → `json.loads` → 调用 → 异常包成错误串（8 行）
2. `run_agent()` 里的 assistant 回填（约 14 行）
3. `run_agent()` 里的执行 + tool 回填（约 6 行）

**自测**
- 为什么必须把 assistant 消息（含 `tool_calls`）回填？不回填会怎样？
- 工具抛异常时，为什么返回错误字符串而不是抛出去？
- 模型连续 8 轮都在要工具，会发生什么？这个保护叫什么？

**坑**：忘了 `tool_calls` 回填 → 死循环且不报错；`arguments` 当 dict 用 → `TypeError`；
`tool_call_id` 对不上 → 真实 API 返回 400。

**commit**：`day10: 手写 ReAct 循环 v1`

---

## Day 11 · 正则 + 语料小样本（12/09 二）

**读**（20 分钟）：

| # | 材料 | 读哪部分 | 读完要能答 |
|---|---|---|---|
| 1 | `F:\Projects\python-playground\notes\day11-regex.md` | §1–§4（六个概念 + 五个清洗模式） | 为什么 `.*?` 洗标签不安全 |
| 2 | `scripts\clean_corpus.py` 顶部 docstring | 4 个 TODO 的要求 | 清洗顺序为什么不能反 |

**学**
- 正则六个概念：字符类 / 量词 / **非贪婪 `*?`** / 分组与 `(?: )` / 锚点与 `re.M` / 转义
- 五个清洗模式：front matter、HTML 标签、图片、链接留文字、空白归一
- **顺序**：front matter → 行内标记 → 空白（顺序错会互相破坏）
- `[^>]+` 比 `.*?` 安全（不会跨标签吞）；`re.compile` 用于循环里反复匹配
- 能用 `str.replace` 就别用正则（快 5 倍）

**写**：`scripts/clean_corpus.py`（4 个 TODO）
1. `strip_front_matter`（1 行）
2. `strip_inline_markup`（5 行）
3. `normalize_whitespace`（3 行）
4. `clean_text`（4 行，把前三个按顺序串起来）

**验收**：`uv run pytest -q` → **235 passed**；然后跑一遍真实语料

```powershell
uv run python scripts/clean_corpus.py --src data/raw/chroma-docs --out data/raw/chunks.jsonl --target 100
```

**语料已就位**（12/09 下载，137 个 md/mdx，768 KB）：
- 全量可切 **1547 块**，中位长度 512 字符（目标 200–2000 ✓）
- 100 块样例已生成在 `data/raw/chunks.jsonl`（gitignored）

**今天发现的真实问题（写进 W4 的改进清单）**
1. `mintlify/guides/build/agentic-search.mdx` 里混进了一大段**文学批评论文的参考文献**（不是 Chroma 文档）
   → 说明真实语料永远是脏的，**必须抽查**；W4 加"参考文献/目录"过滤
2. Markdown **表格被 512 字固定切片切断**（`| Equal | == |` 这种半行）
   → W4 改成**按标题切分**（语义切分），而不是固定长度
3. `agentic-search.mdx` 一个文件产出 80 块（占样例 80%）
   → 语料分布不均，按标题切 + 每文件块数上限可解决

**坑**：`re.sub(r"^$", "", text)` 不加 `re.M` 什么都不做；先处理链接再删图片会留下孤立的 `!`。

**commit**：`day11: 正则清洗 + 100 chunk 语料`

---

## Day 12 · 待补（每天开始前在这里加「学」）

| 日期 | 主线 | 验收 |
|---|---|---|
| 12/09 二 | 正则 + loguru（补课）→ 顺带做 100 chunk 语料小样本 | 能清洗一段脏文本 |
| 12/10 三 | ReAct 第 2 遍（合上 agent.py）+ Plan-and-Solve 对比 | M2 冲刺 |
| 12/11 四 | **垂域已定（开源文档）** + 语料扩充到 350 chunk | 垂域一页纸 + 评测集 5 条 |
| 12/12 六 | LLM 原理 4h（attention / KV cache / 位置编码） | 两张面试卡 |
| 12/13 日 | **M2 验收** + 提示词工程 2h | 2 份 <200 行实现 |

---

## 本周新增的知识点 → 教学日（承接 `week1.md` 顶部那张表）

| 语法 / 知识点 | 第一次用在哪 | 教在 |
|---|---|---|
| `BaseModel` / `Field` / `ValidationError` | Day 7 `models.py` | Day 7 |
| `model_validate_json` / `model_dump` / `model_json_schema` | Day 7 | Day 7 |
| `Literal[...]` | Day 7 `scope` | Day 7 |
| `type[X]`（类本身当参数） | Day 7 `validate_args` | Day 7 |
| `X \| None` 可选字段 | Day 7 `note` | Day 5 起已用，Day 7 正式讲 |
| `default_factory` | Day 7 `tags` | Day 7 |
