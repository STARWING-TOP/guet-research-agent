# 垂域研究助手（GUET Research Agent）

一个从零手写的 ReAct Agent：本地语料检索 + 工具调用 + 带引用的回答。
不依赖 LangChain，循环、工具注册、检索全部自己实现，方便逐层拆解和面试讲解。

> 状态：**W2 阶段** — ReAct 循环 + 工具注册已跑通；`scripts/` 下有 6 个
> **带测试的练习工具**（`.env` 解析 / 文本分块 / 重试装饰器 / 类与异常 / 生成器 / CLI 统计）；
> 检索层（RAG）计划在 W4 接入。

## 快速开始

```bash
cp .env.example .env          # Windows: copy .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY

uv sync                       # 装基础依赖（约 35 个包，几十秒）
uv run pytest -q              # 冒烟测试（不需要 API key）
uv run python -m agent.cli --tool
uv run python -m agent.cli "现在几点，顺便算一下 23*47" --verbose
```

> **W4 才需要的检索依赖**（torch cu128 + sentence-transformers + chromadb，约 2.6GB）：
> `uv sync --extra rag`。官方源在国内约 2MB/s，建议挂着跑二十分钟。

## 环境说明（Windows 踩坑记录）

| 坑 | 现象 | 处理 |
|---|---|---|
| `zoneinfo` 找不到时区 | `ZoneInfoNotFoundError: Asia/Shanghai` | 依赖里加 `tzdata`（已加） |
| RTX 5050 是 Blackwell(sm_120) | `no kernel image is available` | 必须用 cu128 的 torch（已在 pyproject 配好） |
| 中文输出乱码 | 终端里中文变方块/问号 | 设 `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`（已设） |
| C 盘只剩 49GB | 模型和缓存吃满 | `HF_HOME`、`UV_CACHE_DIR` 全部指向 F:（已设） |

## 架构

> 完整的流程图、`messages` 演化过程、四个关键设计决策见 **[docs/architecture.md](docs/architecture.md)**（GitHub 上 Mermaid 图会直接渲染）。

```
question
   │
   ▼
┌─────────────┐   tool_calls    ┌──────────────┐
│  ReAct 循环  │ ──────────────▶ │  工具注册表   │
│  agent.py   │ ◀────────────── │  tools/      │
└─────────────┘   tool result   └──────────────┘
   │                                   │
   │ 最终回答（带 [1][2] 引用）          ├─ retrieve   （待接入）
   ▼                                   ├─ fetch_url  （待接入）
  CLI / Web                            ├─ calculator
                                       └─ now
```

| 模块 | 职责 | 状态 |
|---|---|---|
| `config.py` | pydantic Settings，读 `.env` | ✅ |
| `llm.py` | DeepSeek 客户端、重试、token 记账 | ✅ |
| `tools/base.py` | 装饰器注册 + pydantic 自动生成 schema | ✅ |
| `tools/builtin.py` | `now` / `calculator` | ✅ |
| `agent.py` | ReAct 循环 | ✅ v0.1 |
| `rag/` | chunk / embed / store / rerank | ⬜ W4 |
| `api.py` | FastAPI + SSE 流式 | ⬜ W6 |
| `eval/` | 20 条评测集 + 报告 | 🟡 种子 5 条 |

## 评测

> W6 接入。届时贴真实数字（优化前 → 优化后）：引用可追溯率、关键事实覆盖率、平均延迟、单次成本。
> 现在还没有数字，所以先不摆空表。

## 路线图

逐日进度见 **[docs/python-14days.md](docs/python-14days.md)**，踩坑与每日笔记记在 [docs/notes.md](docs/notes.md)。

- [x] W1–W2 环境 + Python 基础 + 首次 function calling（环境/API/仓库已打通）
- [ ] W3 合上 `agent.py` 手写三遍 ReAct / Plan-and-Solve / Reflection
- [ ] W4 RAG 底座（bge-m3 + Chroma + reranker）
- [ ] W5 串联 v1（5 个工具 + 引用）
- [ ] W6 评测 + Langfuse trace + 流式 Web
- [ ] W7 Docker 部署 + demo 视频
- [ ] W8 简历 + 投递

## 目录

```
src/agent/      核心代码
  tools/        工具（新增工具：写函数 + @tool + 在 __init__ 里 import）
  rag/          检索（W4 填充）
eval/           评测集与脚本
data/raw/       原始语料（不进 git）
data/index/     向量库（不进 git）
docs/           学习清单与笔记（语料说明见 docs/corpus.md）
tests/          测试
```

## License

MIT
