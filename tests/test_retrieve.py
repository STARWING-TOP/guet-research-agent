"""Day 17 的测试：retrieve 工具（离线，不加载模型、不打 API）

跑法：uv run --extra rag pytest tests/test_retrieve.py -q
"""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any

import agent.tools.retrieve as retrieve_mod
from agent.agent import SYSTEM_PROMPT
from agent.tools import REGISTRY, call
from agent.tools.retrieve import RetrieveArgs, format_hits, retrieve

HITS: list[dict[str, Any]] = [
    {"source": "a.md", "text": "创建集合", "score": 0.61, "rerank_score": 0.9},
    {"source": "b.md", "text": "删除集合", "score": 0.59, "rerank_score": 0.5},
    {"source": "c.md", "text": "天气不错", "score": 0.40, "rerank_score": 0.1},
]


# ======================================================================
# 【预习】三条现在就是绿的
# ======================================================================
def test_system_prompt_asks_for_citations() -> None:
    assert "[1][2]" in SYSTEM_PROMPT


def test_retrieve_args_fields() -> None:
    fields = RetrieveArgs.model_fields
    assert "query" in fields
    assert "k" in fields
    assert fields["k"].default == 5


def test_retrieve_is_in_registry_when_module_imported() -> None:
    assert "retrieve" in REGISTRY


# ======================================================================
# A 组：format_hits
# ======================================================================
def test_format_hits_ids_start_at_one() -> None:
    got = format_hits(HITS)
    assert [h["id"] for h in got] == [1, 2, 3]


def test_format_hits_keeps_only_three_fields() -> None:
    for h in format_hits(HITS):
        assert set(h) == {"id", "source", "text"}


def test_format_hits_preserves_order() -> None:
    got = format_hits(HITS)
    assert [h["text"] for h in got] == ["创建集合", "删除集合", "天气不错"]


def test_format_hits_empty() -> None:
    assert format_hits([]) == []


# ======================================================================
# B 组：retrieve
# ======================================================================
def test_retrieve_returns_json(monkeypatch: Any) -> None:
    monkeypatch.setattr(retrieve_mod, "search", lambda q, k: HITS)
    data = json.loads(retrieve("how to create a collection"))
    assert len(data["hits"]) == 3
    assert data["hits"][0]["id"] == 1


def test_retrieve_passes_query_and_k(monkeypatch: Any) -> None:
    seen: dict[str, Any] = {}

    def spy(q: str, k: int) -> list[dict[str, Any]]:
        seen["q"] = q
        seen["k"] = k
        return []

    monkeypatch.setattr(retrieve_mod, "search", spy)
    retrieve("你好", 3)
    assert seen == {"q": "你好", "k": 3}


def test_retrieve_empty_hits(monkeypatch: Any) -> None:
    monkeypatch.setattr(retrieve_mod, "search", lambda q, k: [])
    assert json.loads(retrieve("x")) == {"hits": []}


def test_retrieve_via_registry_call(monkeypatch: Any) -> None:
    monkeypatch.setattr(retrieve_mod, "search", lambda q, k: HITS)
    out = json.loads(call("retrieve", '{"query": "how to create a collection"}'))
    assert len(out["hits"]) == 3


def test_retrieve_rejects_missing_query() -> None:
    out = json.loads(call("retrieve", "{}"))
    assert "error" in out


def test_retrieve_is_registered_by_package_import() -> None:
    """`from agent.tools import REGISTRY` 之后就有 retrieve（导入即注册）。"""
    code = "from agent.tools import REGISTRY; print('retrieve' in REGISTRY)"
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert proc.stdout.strip() == "True"
