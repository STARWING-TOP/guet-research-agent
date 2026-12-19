"""usage 记账与统计的测试（离线，不打 API）"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from usage import by_day, in_range, load_records, totals  # noqa: E402

import agent.llm as llm_mod  # noqa: E402
from agent.llm import cost_cny  # noqa: E402


def _rec(ts: str, in_: int, out: int, cost: float = 0.001) -> dict[str, Any]:
    return {"ts": ts, "in": in_, "out": out, "cost": cost}


def test_load_missing_file(tmp_path: Path) -> None:
    assert load_records(tmp_path / "nope.jsonl") == []


def test_load_skips_blank_lines(tmp_path: Path) -> None:
    f = tmp_path / "u.jsonl"
    f.write_text(
        json.dumps(_rec("2026-12-19T10:00:00+08:00", 10, 5)) + "\n\n",
        encoding="utf-8",
    )
    rows = load_records(f)
    assert len(rows) == 1
    assert rows[0]["in"] == 10


def test_totals_empty() -> None:
    assert totals([]) == {"calls": 0, "in": 0, "out": 0, "cost": 0}


def test_totals_sums() -> None:
    rs = [
        _rec("2026-12-19T10:00:00+08:00", 100, 20, 0.001),
        _rec("2026-12-19T11:00:00+08:00", 50, 10, 0.002),
    ]
    t = totals(rs)
    assert t["calls"] == 2
    assert t["in"] == 150
    assert t["out"] == 30
    assert abs(t["cost"] - 0.003) < 1e-9


def test_by_day_groups_and_sorts() -> None:
    rs = [
        _rec("2026-12-19T10:00:00+08:00", 2, 2),
        _rec("2026-12-18T10:00:00+08:00", 1, 1),
        _rec("2026-12-19T11:00:00+08:00", 3, 3),
    ]
    d = by_day(rs)
    assert list(d) == ["2026-12-18", "2026-12-19"]
    assert d["2026-12-19"]["in"] == 5


def test_in_range_is_inclusive() -> None:
    rs = [
        _rec("2026-12-18T10:00:00+08:00", 1, 1),
        _rec("2026-12-19T10:00:00+08:00", 1, 1),
    ]
    got = in_range(rs, date(2026, 12, 19), date(2026, 12, 19))
    assert len(got) == 1
    assert got[0]["ts"].startswith("2026-12-19")


def test_cost_formula() -> None:
    assert cost_cny(1_000_000, 0) == 2.0
    assert cost_cny(0, 1_000_000) == 8.0


def test_append_usage_writes_one_line(monkeypatch: Any, tmp_path: Path) -> None:
    log = tmp_path / "data" / "usage.jsonl"
    monkeypatch.setattr(llm_mod, "USAGE_LOG", log)
    llm_mod.append_usage(1000, 500)
    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["in"] == 1000
    assert rows[0]["out"] == 500
    assert abs(rows[0]["cost"] - (1000 * 2e-6 + 500 * 8e-6)) < 1e-9
    assert "ts" in rows[0]


def test_append_usage_appends_not_overwrites(monkeypatch: Any, tmp_path: Path) -> None:
    log = tmp_path / "usage.jsonl"
    monkeypatch.setattr(llm_mod, "USAGE_LOG", log)
    llm_mod.append_usage(10, 5)
    llm_mod.append_usage(20, 10)
    assert len(log.read_text(encoding="utf-8").splitlines()) == 2
