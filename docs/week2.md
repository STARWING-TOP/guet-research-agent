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

## Day 8–12 · 待补（每天开始前在这里加「学」）

| 日期 | 主线 | 验收 |
|---|---|---|
| 12/03 四 | asyncio ①：coroutine / await / gather / create_task | 3 个请求真正并发 |
| 12/04 五 | asyncio ②：超时 / 并发限制 / 异常传播 + `httpx.AsyncClient` | 10 并发带超时 |
| 12/05 六 | 首次调 DeepSeek（非流式 → 流式）+ JSON 契约 | 终端里字一个个蹦 |
| 12/06 日 | function calling 端到端 + **M1** + 简历 v0.5 + 70 家清单 + mock 测试 | M1 验收 |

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
