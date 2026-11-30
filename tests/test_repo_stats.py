"""Day 6 练习的测试。跑法：uv run pytest tests/test_repo_stats.py -q

今天不只是测函数，还测 **CLI 本身**：参数解析、退出码、JSON 输出。
`main(argv)` 特意留了 argv 参数，就是为了让测试不碰真实命令行。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from repo_stats import (  # noqa: E402
    SUFFIX_NONE,
    build_json,
    collect,
    iter_files,
    main,
    render_table,
    suffix_of,
    top_rows,
)


def _make_tree(root: Path) -> Path:
    """造一棵测试目录树：

        root/a.py           (16 字节)
        root/b.py           (8 字节)
        root/readme.md      (5 字节)
        root/Makefile       (4 字节，无后缀)
        root/sub/c.py       (1 字节)
        root/.venv/skip.py  (应当被排除)
        root/__pycache__/x.pyc  (应当被排除)
    """
    root.mkdir(parents=True, exist_ok=True)
    (root / "a.py").write_text("x" * 16, encoding="utf-8")
    (root / "b.py").write_text("x" * 8, encoding="utf-8")
    (root / "readme.md").write_text("x" * 5, encoding="utf-8")
    (root / "Makefile").write_text("x" * 4, encoding="utf-8")
    (root / "sub").mkdir(exist_ok=True)
    (root / "sub" / "c.py").write_text("x" * 1, encoding="utf-8")
    (root / ".venv").mkdir(exist_ok=True)
    (root / ".venv" / "skip.py").write_text("x" * 100, encoding="utf-8")
    (root / "__pycache__").mkdir(exist_ok=True)
    (root / "__pycache__" / "x.pyc").write_bytes(b"\x00" * 50)
    return root


EXCLUDE = {".venv", "__pycache__"}


# ======================================================================
# A 组：iter_files / suffix_of / collect
# ======================================================================
def test_iter_files_finds_all_files(tmp_path: Path) -> None:
    root = _make_tree(tmp_path)
    got = sorted(p.name for p in iter_files(root, set()))
    assert got == ["Makefile", "a.py", "b.py", "c.py", "readme.md", "skip.py", "x.pyc"]


def test_iter_files_skips_excluded_dirs(tmp_path: Path) -> None:
    root = _make_tree(tmp_path)
    got = sorted(p.name for p in iter_files(root, EXCLUDE))
    assert got == ["Makefile", "a.py", "b.py", "c.py", "readme.md"]
    assert "skip.py" not in got
    assert "x.pyc" not in got


def test_iter_files_yields_only_files(tmp_path: Path) -> None:
    root = _make_tree(tmp_path)
    for p in iter_files(root, EXCLUDE):
        assert p.is_file(), f"{p} 是目录，不该产出"


def test_iter_files_is_generator(tmp_path: Path) -> None:
    root = _make_tree(tmp_path)
    obj = iter_files(root, EXCLUDE)
    assert hasattr(obj, "__next__"), "要用 yield 写，不要 return 一个 list"


def test_suffix_of_basic() -> None:
    assert suffix_of(Path("a.py")) == ".py"
    assert suffix_of(Path("a.tar.gz")) == ".gz"  # 只取最后一段


def test_suffix_of_lowercases() -> None:
    assert suffix_of(Path("A.PY")) == ".py"


def test_suffix_of_no_suffix() -> None:
    assert suffix_of(Path("Makefile")) == SUFFIX_NONE
    assert suffix_of(Path(".gitignore")) == SUFFIX_NONE  # 点开头是隐藏文件，不是后缀


def test_collect_counts_and_bytes(tmp_path: Path) -> None:
    root = _make_tree(tmp_path)
    stats = collect(iter_files(root, EXCLUDE))
    assert stats[".py"]["count"] == 3  # a.py b.py sub/c.py
    assert stats[".py"]["bytes"] == 16 + 8 + 1
    assert stats[".md"]["count"] == 1
    assert stats[SUFFIX_NONE]["count"] == 1


def test_collect_largest_file(tmp_path: Path) -> None:
    root = _make_tree(tmp_path)
    stats = collect(iter_files(root, EXCLUDE))
    size, name = stats[".py"]["largest"]
    assert size == 16 and name == "a.py"


def test_collect_empty() -> None:
    assert collect([]) == {}


# ======================================================================
# B 组：top_rows / render_table / build_json
# ======================================================================
def test_top_rows_sorted_by_bytes_desc() -> None:
    stats = {
        ".py": {"count": 3, "bytes": 25, "largest": (16, "a.py")},
        ".md": {"count": 1, "bytes": 5, "largest": (5, "readme.md")},
    }
    rows = top_rows(stats, 5)
    assert rows[0][0] == ".py"  # 字节多的在前
    assert rows[1][0] == ".md"


def test_top_rows_limits_n() -> None:
    stats = {
        ".py": {"count": 1, "bytes": 30, "largest": (30, "a.py")},
        ".md": {"count": 1, "bytes": 20, "largest": (20, "b.md")},
        ".json": {"count": 1, "bytes": 10, "largest": (10, "c.json")},
    }
    assert len(top_rows(stats, 2)) == 2
    assert [r[0] for r in top_rows(stats, 2)] == [".py", ".md"]


def test_top_rows_row_shape() -> None:
    stats = {".py": {"count": 2, "bytes": 24, "largest": (16, "a.py")}}
    assert top_rows(stats, 5) == [(".py", 2, 24, "a.py")]


def test_top_rows_empty() -> None:
    assert top_rows({}, 3) == []


def test_render_table_has_header() -> None:
    out = render_table([(".py", 2, 24, "a.py")])
    assert "后缀" in out and "文件数" in out and "总字节" in out


def test_render_table_rows_count() -> None:
    out = render_table([(".py", 2, 24, "a.py"), (".md", 1, 5, "r.md")])
    assert len(out.splitlines()) == 3  # 表头 + 2 行


def test_build_json_roundtrip() -> None:
    stats = {".py": {"count": 2, "bytes": 24, "largest": (16, "a.py")}}
    parsed = json.loads(build_json(stats))
    assert parsed[".py"]["count"] == 2


def test_build_json_does_not_escape_chinese() -> None:
    out = build_json({SUFFIX_NONE: {"count": 1, "bytes": 4, "largest": (4, "Makefile")}})
    assert SUFFIX_NONE in out, "要加 ensure_ascii=False，否则中文被转成 \\uXXXX"
    assert "\\u" not in out


# ======================================================================
# C 组：CLI 入口（main + argparse）
# ======================================================================
def test_main_prints_table(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _make_tree(tmp_path)
    code = main(["--path", str(root), "--top", "3"])
    out = capsys.readouterr().out
    assert code == 0
    assert "后缀" in out
    assert ".py" in out


def test_main_json_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _make_tree(tmp_path)
    code = main(["--path", str(root), "--json"])
    out = capsys.readouterr().out
    assert code == 0
    data = json.loads(out)  # 必须是合法 JSON
    assert data[".py"]["count"] == 3


def test_main_top_limits_rows(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _make_tree(tmp_path)
    main(["--path", str(root), "--top", "1"])
    out = capsys.readouterr().out
    assert len(out.strip().splitlines()) == 2  # 表头 + 1 行


def test_main_exclude_from_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _make_tree(tmp_path)
    (root / "vendor").mkdir()
    (root / "vendor" / "big.py").write_text("x" * 999, encoding="utf-8")

    main(["--path", str(root), "--exclude", ".venv,__pycache__,vendor", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data[".py"]["bytes"] == 25, "vendor/big.py 应该被 --exclude 排除"


def test_main_missing_dir_returns_1(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--path", "这个目录不存在"])
    err = capsys.readouterr().err
    assert code == 1
    assert "不存在" in err


def test_main_default_path_is_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _make_tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    code = main([])  # 不给 --path，默认 "."
    assert code == 0
