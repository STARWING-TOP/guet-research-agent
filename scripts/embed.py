"""Day 13 练习：把语料变成向量（bge-m3）

跑法：
    uv run pytest tests/test_embed.py -q                 # **不加载模型**，离线秒跑
    uv run python scripts/embed.py --limit 100           # 真跑一次（会下载/加载 bge-m3）

要做的只有两个函数：

    encode_texts(encoder, texts, batch_size)   # 批量算向量，返回 (n, 1024) 数组
    cosine_topk(query_vec, matrix, k)          # 找最像的 k 条

为什么测试不加载模型：bge-m3 有 2.2GB，加载要十几秒。
所以把"编码器"做成参数（依赖注入，和 Day 10 的假模型一个套路）——
测试里传假的，真跑时传 `model.encode`。

C++ 对照：
    std::vector<std::vector<float>>   → numpy 的 (n, dim) 二维数组
    两层 for 循环算点积                → `matrix @ q`（一次矩阵乘）
    自己写快速排序找 top-k              → np.argsort 取尾部 k 个
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

MODEL_NAME = "BAAI/bge-m3"
DIM = 1024
BATCH_SIZE = 8

ROOT = Path(__file__).resolve().parents[1]
"""项目根目录（相对路径都从它算）。"""

# DataLoader 式编码器：输入 list[str]，输出 (n, dim) 的数组
Encoder = Any


# ======================================================================
# 已写好：读 chunks.jsonl
# ======================================================================
def load_chunks(path: Path) -> list[dict[str, Any]]:
    """读 Day 11 产出的 jsonl，每行 {"source": ..., "index": ..., "text": ...}。"""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


# ======================================================================
# A 组：批量编码
# ======================================================================
def encode_texts(
    encoder: Encoder,
    texts: list[str],
    batch_size: int = BATCH_SIZE,
) -> np.ndarray:
    """把一批文本编码成向量矩阵，形状 (len(texts), DIM)，dtype float32。

    要求：
        1. 按 batch_size **分批**调用 encoder（不要一次全塞，也不要一条条调）
        2. 返回的是 **numpy 数组**，不是 list of list
        3. 顺序和输入一致（batch 1 的结果在前）
        4. 空输入 → 返回形状 (0, DIM) 的空数组

    提示（约 8 行）：
        out: list[np.ndarray] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            vecs = encoder(batch)
            out.append(np.asarray(vecs, dtype=np.float32))
        if not out:
            return np.zeros((0, DIM), dtype=np.float32)
        return np.vstack(out)

    逐行解释：
        range(0, n, batch_size)   ← 0, 8, 16, ... 每次取 8 条
        texts[i : i + batch_size] ← 切片取这一批（越界自动截断）
        np.asarray(..., float32)  ← 确保是数组且是单精度（省一半内存）
        np.zeros((0, DIM))        ← 空输入的特殊情况（vstack 空列表会报错）
        np.vstack(out)            ← 把若干个 (k, dim) 竖着摞成 (n, dim)
    """
    # TODO(你·A1): 约 8 行
    out: list[np.ndarray] = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        vecs = encoder(batch)
        out.append(np.asarray(vecs, dtype=np.float32))
    if not out:
        return np.zeros((0, DIM), dtype=np.float32)
    return np.vstack(out)



# ======================================================================
# B 组：找最相似的 k 条
# ======================================================================
def cosine_topk(
    query_vec: np.ndarray,
    matrix: np.ndarray,
    k: int = 5,
) -> list[tuple[int, float]]:
    """返回 [(下标, 相似度), ...]，按相似度**从高到低**，最多 k 条。

    要求：
        1. 先把 query 和 matrix 的每行**归一化**（除以它们的模长）
        2. 相似度 = 归一化后的点积
        3. 取最大的 k 个，从大到小排序
        4. k 比条数大时，返回全部（不要报错）

    提示（约 6 行）：
        q = query_vec / (np.linalg.norm(query_vec) + 1e-12)
        m = matrix / (np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-12)
        scores = m @ q
        order = np.argsort(scores)[::-1][:k]
        return [(int(i), float(scores[i])) for i in order]

    逐行解释：
        np.linalg.norm(x)             ← 向量的模长（长度）
        matrix 的 axis=1, keepdims    ← 按"每一行"算模长，并保持 (n,1) 形状好做除法
        + 1e-12                       ← 防止零向量除出 nan
        m @ q                         ← 一次矩阵乘 = 算完所有相似度
        np.argsort(...)[::-1]         ← 从小到大排完再反过来 = 从大到小
        [:k]                          ← 取前 k 个（比 k 少也不会报错）
        [(int(i), float(s)) ...]      ← numpy 整数转成 Python 整数，方便 json

    为什么用点积而不是真的套余弦公式：因为归一化了 |a|=|b|=1，
    cos(a,b)=a·b，省掉一次除法。
    """
    # TODO(你·B1): 约 6 
    q = query_vec / (np.linalg.norm(query_vec) + 1e-12)
    m = matrix / (np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-12)
    scores = m @ q
    order = np.argsort(scores)[::-1][:k]
    return [(int(i), float(scores[i])) for i in order]

   


# ======================================================================
# 已写好：存盘 / 读盘
# ======================================================================
def save_index(path: Path, chunks: list[dict[str, Any]], vectors: np.ndarray) -> None:
    """把向量和来源一起存成 .npz（numpy 的压缩包）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        vectors=vectors,
        sources=np.array([c["source"] for c in chunks]),
        texts=np.array([c["text"] for c in chunks]),
    )


def load_index(path: Path) -> dict[str, np.ndarray]:
    data = np.load(path, allow_pickle=False)
    return {k: data[k] for k in data.files}


# ======================================================================
# 真实运行（会加载模型）
# ======================================================================
def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", default=ROOT / "data/raw/chunks.jsonl", type=Path)
    parser.add_argument("--out", default=ROOT / "data/index/embeddings.npz", type=Path)
    parser.add_argument("--limit", default=100, type=int)
    args = parser.parse_args()

    chunks = load_chunks(args.chunks)[: args.limit]
    if not chunks:
        print("没有语料，先跑 Day 11 的 clean_corpus.py")
        return 1
    print(f"加载 {len(chunks)} 条语料，准备加载模型 {MODEL_NAME} …")

    from sentence_transformers import SentenceTransformer  # 延迟导入，测试不需要

    # 本地目录优先（离线也能跑）；没有就走模型名，从 HF 下载
    local = Path(__file__).resolve().parents[1] / "data" / "models" / "bge-m3"
    model = SentenceTransformer(str(local) if local.is_dir() else MODEL_NAME)
    vectors = encode_texts(model.encode, [c["text"] for c in chunks])
    save_index(args.out, chunks, vectors)
    print(f"向量形状 {vectors.shape} → {args.out}")

    # 自检：用一句话去搜
    q = model.encode(["how to create a collection"], normalize_embeddings=True)
    for idx, score in cosine_topk(np.asarray(q[0], dtype=np.float32), vectors, k=3):
        print(f"  {score:.3f}  {chunks[idx]['source']}  {chunks[idx]['text'][:50]!r}")
    return 0


# ======================================================================
# 自测题
#   1. 为什么归一化之后可以用点积代替余弦？
#   2. 为什么 encode 要分批，而不是一条条调？
#   3. 测试为什么不加载真模型来测？
# ======================================================================


if __name__ == "__main__":
    sys.exit(main())
