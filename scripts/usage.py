"""查询累计花费：读 data/usage.jsonl（llm.py 每次 API 调用追加一行）。

用法：
    uv run python scripts/usage.py            # 今天 / 本周 / 本月 / 总计
    uv run python scripts/usage.py --days     # 再加一张按天明细
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
USAGE_LOG = ROOT / "data" / "usage.jsonl"


def load_records(path: Path = USAGE_LOG) -> list[dict[str, Any]]:
    """读 jsonl；文件不存在返回空列表，空行跳过。"""
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def totals(records: list[dict[str, Any]]) -> dict[str, float]:
    return {
        "calls": len(records),
        "in": sum(r["in"] for r in records),
        "out": sum(r["out"] for r in records),
        "cost": sum(r["cost"] for r in records),
    }


def by_day(records: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        groups[r["ts"][:10]].append(r)
    return {day: totals(rs) for day, rs in sorted(groups.items())}


def in_range(
    records: list[dict[str, Any]], start: date, end: date
) -> list[dict[str, Any]]:
    """ts 的日期在 [start, end] 闭区间内。"""
    out = []
    for r in records:
        d = date.fromisoformat(r["ts"][:10])
        if start <= d <= end:
            out.append(r)
    return out


def _line(label: str, t: dict[str, float]) -> str:
    return (
        f"  {label:<22} calls={int(t['calls']):<4} "
        f"in={int(t['in']):>9,} out={int(t['out']):>8,}  ¥{t['cost']:.4f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="查询 agent 累计花费")
    parser.add_argument("--days", action="store_true", help="按天列出明细")
    args = parser.parse_args()

    records = load_records()
    if not records:
        print("没有记录。先跑一次 agent（会写 data/usage.jsonl）。")
        return

    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)

    print(f"usage.jsonl: {len(records)} 条记录")
    print(_line(f"今天 {today:%m-%d}", totals(in_range(records, today, today))))
    print(
        _line(
            f"本周 {week_start:%m-%d}–{today:%m-%d}",
            totals(in_range(records, week_start, today)),
        )
    )
    print(_line(f"本月 {today:%Y-%m}", totals(in_range(records, month_start, today))))
    print(_line("总计", totals(records)))

    if args.days:
        print("\n按天：")
        for day, t in by_day(records).items():
            print(_line(day, t))


if __name__ == "__main__":
    main()
