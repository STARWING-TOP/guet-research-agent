"""Day 11 练习的测试：语料清洗 + 切片（离线）

跑法：uv run pytest tests/test_clean_corpus.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from clean_corpus import (  # noqa: E402
    MIN_CHUNK_CHARS,
    build_chunks,
    clean_text,
    load_docs,
    normalize_whitespace,
    strip_front_matter,
    strip_inline_markup,
)


# ======================================================================
# 【预习】三条现在就是绿的
# ======================================================================
def test_chunk_text_is_importable() -> None:
    """今天的切片复用 Day 2 的函数，先确认它可用。"""
    from chunk import chunk_text

    assert chunk_text("abcdefghij", 4, 1) == ["abcd", "defg", "ghij"]


def test_min_chunk_chars_is_positive() -> None:
    assert MIN_CHUNK_CHARS > 0


def test_clean_pipeline_is_callable() -> None:
    assert callable(clean_text)


# ======================================================================
# A1：strip_front_matter
# ======================================================================
def test_strip_front_matter_removes_header() -> None:
    text = "---\ntitle: Collections\n---\n\n# Collections\n"
    assert strip_front_matter(text).strip() == "# Collections"


def test_strip_front_matter_no_header_unchanged() -> None:
    text = "# Collections\n\nHello.\n"
    assert strip_front_matter(text) == text


def test_strip_front_matter_multiple_fields() -> None:
    text = "---\ntitle: A\ntags: [x, y]\nweight: 12\n---\nbody\n"
    assert strip_front_matter(text).strip() == "body"


def test_strip_front_matter_keeps_horizontal_rules_inside_body() -> None:
    """正文里的 `---`（分割线）不能被误吃。"""
    text = "---\ntitle: A\n---\n\npart 1\n\n---\n\npart 2\n"
    out = strip_front_matter(text)
    assert "part 1" in out
    assert "part 2" in out
    assert "title" not in out


# ======================================================================
# A2：strip_inline_markup
# ======================================================================
def test_strip_html_tags_keep_text() -> None:
    assert strip_inline_markup("<Note>hello</Note>") == "hello"


def test_strip_jsx_self_closing() -> None:
    assert strip_inline_markup('text <img src="/a.png" /> more') == "text  more"


def test_remove_images_entirely() -> None:
    assert strip_inline_markup("see ![diagram](/img/d.png) here") == "see  here"


def test_link_keeps_text_only() -> None:
    assert strip_inline_markup("read [API reference](https://x.dev/ref) now") == (
        "read API reference now"
    )


def test_image_before_link_no_stray_bang() -> None:
    """先删图片再处理链接，否则会剩下一个孤零零的 `!`。"""
    out = strip_inline_markup("a ![alt](u) b [text](v) c")
    assert "!" not in out
    assert out.strip() == "a  b text c"


def test_bold_and_inline_code() -> None:
    assert strip_inline_markup("**重要** 和 `code`") == "重要 和 code"


def test_multiple_links_on_one_line() -> None:
    out = strip_inline_markup("[a](u1) and [b](u2)")
    assert out == "a and b"


# ======================================================================
# A3：normalize_whitespace
# ======================================================================
def test_trailing_spaces_removed_per_line() -> None:
    assert normalize_whitespace("a   \nb\t\n") == "a\nb"


def test_three_blank_lines_become_one() -> None:
    assert normalize_whitespace("a\n\n\n\n\nb") == "a\n\nb"


def test_single_blank_line_kept() -> None:
    assert normalize_whitespace("a\n\nb") == "a\n\nb"


def test_strip_leading_and_trailing() -> None:
    assert normalize_whitespace("\n\n  a  \n\n") == "a"


# ======================================================================
# B1：clean_text 流水线
# ======================================================================
SAMPLE = """---
title: Collections
---

# Collections

<Note>This is a note.</Note>

You can create a collection with `client.create_collection("my")`.
See the [API reference](https://docs.trychroma.com/reference) for details.

![diagram](/img/d.png)

""" + "```python\nclient.create_collection('x')\n```\n"


def test_clean_text_full_pipeline() -> None:
    out = clean_text(SAMPLE)
    assert "title:" not in out, "front matter 没去掉"
    assert "<Note>" not in out, "HTML 标签没去掉"
    assert "https://" not in out, "链接 URL 没去掉"
    assert "![diagram]" not in out, "图片没去掉"
    assert "```" not in out, "代码围栏标记没去掉"
    assert "client.create_collection('x')" in out, "代码内容被误删了"
    assert "API reference" in out, "链接文字被误删了"


def test_clean_text_is_idempotent() -> None:
    """洗两遍应该和洗一遍一样（幂等）。"""
    once = clean_text(SAMPLE)
    assert clean_text(once) == once


def test_clean_text_empty() -> None:
    assert clean_text("") == ""


# ======================================================================
# 已写好：load_docs / build_chunks（这两条是"验收用"的，不是练习）
# ======================================================================
def test_load_docs_reads_md_files(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("# A\n", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.mdx").write_text("# B\n", encoding="utf-8")
    (tmp_path / "skip.txt").write_text("no", encoding="utf-8")

    got = dict(load_docs(tmp_path))
    assert set(got) == {"a.md", "sub/b.mdx"}


def test_build_chunks_respects_target(tmp_path: Path) -> None:
    big = "# Title\n\n" + ("word " * 400)
    (tmp_path / "a.md").write_text(big, encoding="utf-8")
    (tmp_path / "b.md").write_text(big, encoding="utf-8")
    chunks = build_chunks(tmp_path, target=3)
    assert len(chunks) == 3


def test_build_chunks_filters_short_pieces(tmp_path: Path) -> None:
    (tmp_path / "tiny.md").write_text("# T\n\nshort\n", encoding="utf-8")
    assert build_chunks(tmp_path, target=10) == []


def test_build_chunks_json_shape(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("# T\n\n" + ("word " * 400), encoding="utf-8")
    chunks = build_chunks(tmp_path, target=1)
    assert set(chunks[0]) == {"source", "index", "text"}
    json.dumps(chunks[0], ensure_ascii=False)  # 必须能序列化
