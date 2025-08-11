import os
import argparse
import json
from pathlib import Path
from typing import List, Dict

try:
    import numpy as np  # type: ignore
except Exception:
    np = None  # type: ignore

try:
    from openai import OpenAI  # type: ignore
except Exception:
    OpenAI = None  # type: ignore

LOCAL_INDEX_DIR = os.getenv("LOCAL_INDEX_DIR", "local_index")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


def iter_files(root: Path, exts: List[str]) -> List[Path]:
    results: List[Path] = []
    for p in root.rglob("*"):
        if p.is_file() and (not exts or any(p.name.endswith(e) for e in exts)):
            results.append(p)
    return results


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def chunk_text(text: str, max_chars: int = 2000, overlap: int = 200) -> List[str]:
    if not text:
        return []
    chunks: List[str] = []
    i = 0
    while i < len(text):
        chunks.append(text[i : i + max_chars])
        i += max_chars - overlap
    return chunks


def embed_texts(texts: List[str]) -> List[List[float]]:
    if not OPENAI_API_KEY or OpenAI is None:
        return []
    client = OpenAI(api_key=OPENAI_API_KEY)
    resp = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [d.embedding for d in resp.data]  # type: ignore[attr-defined]


def main():
    parser = argparse.ArgumentParser(description="Create a local on-disk index for repo search")
    parser.add_argument("path", type=str, help="Path to repo root")
    parser.add_argument("--exts", nargs="*", default=[".md", ".py", ".ts", ".tsx", ".go", ".js"], help="File extensions")
    parser.add_argument("--batch", type=int, default=64, help="Embedding batch size")
    args = parser.parse_args()

    out_dir = Path(LOCAL_INDEX_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    corpus_path = out_dir / "corpus.jsonl"

    docs: List[Dict] = []
    for p in iter_files(Path(args.path), args.exts):
        text = read_text(p)
        for i, chunk in enumerate(chunk_text(text)):
            docs.append({
                "id": f"{p.as_posix()}#{i}",
                "path": p.as_posix(),
                "content": chunk,
            })

    # Optional embeddings
    if OPENAI_API_KEY and OpenAI is not None and docs:
        for i in range(0, len(docs), args.batch):
            batch = docs[i : i + args.batch]
            vectors = embed_texts([d["content"] for d in batch])
            for d, v in zip(batch, vectors):
                d["vector"] = v

    with corpus_path.open("w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d) + "\n")

    print(f"Indexed {len(docs)} chunks into {corpus_path}")


if __name__ == "__main__":
    main()