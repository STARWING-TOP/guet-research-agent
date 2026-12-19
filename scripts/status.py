"""状态快照 —— 每次开工先跑一遍，防止上下文压缩 / 隔天忘记。

用法：
    uv run --extra rag python scripts/status.py

它**只读不写**。输出当前日期、git、测试数、TODO 数、工具、语料，
最后跟 HANDOFF §10 的记录对一下（不一致会提示 ⚠）。
"""

from __future__ import annotations

import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = Path(
    r"C:\Users\STARWING\Documents\deepseek-harness\default-workspace\HANDOFF.md"
)
TZ = ZoneInfo("Asia/Shanghai")


def run(cmd: list[str]) -> str:
    """跑一条命令，返回 stdout+stderr（命令失败也不抛，只把报错当文本）。"""
    p = subprocess.run(
        cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return (p.stdout or "") + (p.stderr or "")


def git_info() -> tuple[str, bool, int]:
    last = run(["git", "log", "-1", "--oneline"]).strip()
    dirty = bool(run(["git", "status", "--porcelain"]).strip())
    n = run(["git", "rev-list", "--count", "HEAD"]).strip()
    return last, dirty, int(n or 0)


def test_summary() -> str:
    out = run([sys.executable, "-m", "pytest", "-q"])
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    return lines[-1] if lines else "(pytest 没有输出)"


def todo_count() -> dict[str, int]:
    res: dict[str, int] = {}
    for name in ("src", "scripts"):
        n = 0
        for p in (ROOT / name).rglob("*.py"):
            if p.name == "status.py":     # 这个脚本自己就含 "TODO(你" 字面量，跳过
                continue
            n += p.read_text(encoding="utf-8", errors="ignore").count("TODO(你")
        res[name] = n
    return res


def tools_list() -> list[str]:
    try:
        from agent.tools import all_schemas

        return [s["function"]["name"] for s in all_schemas()]
    except Exception as e:  # noqa: BLE001
        return [f"(import 失败: {e})"]


def data_info() -> dict[str, str]:
    info: dict[str, str] = {}
    chunks = ROOT / "data/raw/chunks.jsonl"
    info["chunks"] = (
        str(sum(1 for _ in chunks.open(encoding="utf-8"))) if chunks.exists() else "缺失"
    )
    npz = ROOT / "data/index/embeddings.npz"
    if npz.exists():
        try:
            import numpy as np

            info["embeddings"] = str(np.load(npz)["vectors"].shape)
        except Exception as e:  # noqa: BLE001
            info["embeddings"] = f"读取失败: {e}"
    else:
        info["embeddings"] = "缺失"
    info["chroma"] = "存在" if (ROOT / "data/index/chroma").exists() else "缺失"
    info["bge-m3"] = "存在" if (ROOT / "data/models/bge-m3").exists() else "缺失"
    return info


def handoff_numbers() -> dict[str, str]:
    """从 HANDOFF §10 里抓「测试」行的数字。"""
    if not HANDOFF.exists():
        return {}
    text = HANDOFF.read_text(encoding="utf-8")
    m = re.search(r"\|\s*测试\s*\|\s*\*\*(\d+) passed\*\*", text)
    return {"tests": m.group(1)} if m else {}


def main() -> None:
    now = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    last, dirty, n = git_info()
    summary = test_summary()
    todos = todo_count()
    tools = tools_list()
    data = data_info()
    h = handoff_numbers()

    print("=" * 64)
    print(f"状态快照  {now}")
    print("=" * 64)
    print(f"git       {last}  (共 {n} 提交, 工作区{'脏' if dirty else '干净'})")
    print(f"测试      {summary}")
    print(f"TODO      src={todos['src']}  scripts={todos['scripts']}")
    print(f"工具      {', '.join(tools)}")
    print(f"数据      chunks={data['chunks']}  embeddings={data['embeddings']}")
    print(f"          chroma={data['chroma']}  bge-m3={data['bge-m3']}")

    m = re.search(r"(\d+) passed", summary)
    if m and "tests" in h and m.group(1) != h["tests"]:
        print(f"⚠ 与 HANDOFF §10 记录不一致（HANDOFF={h['tests']} passed）→ 更新 §10")
    elif m and "tests" in h:
        print(f"✓ 与 HANDOFF §10 一致（{h['tests']} passed）")
    print("-" * 64)
    print("下一步 → HANDOFF §10")


if __name__ == "__main__":
    main()
