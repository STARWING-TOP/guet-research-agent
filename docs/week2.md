# 第二周清单（W2 · 12/02–12/06，5 天压缩版）

> W1 的「学」清单在 `docs/week1.md`（含知识点 → 教学日对照表）。
> 本周压缩原因：12/01 补做 Day 6，所以 W2 只有 5 天；补课里 7 小时挪到了 W3。
> 逐日细节见 `F:\Projects\personal-plan\roadmap.md` §4。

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

## Day 10–12 · 待补（每天开始前在这里加「学」）

| 日期 | 主线 | 验收 |
|---|---|---|
| 12/07 日 | 简历 v0.5 + 70 家清单 + mock 测试巩固 | 简历半页 |
| 12/08 一 | W3 开始：hello-agents 1–2 章 + ReAct 第 1 遍 | — |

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
