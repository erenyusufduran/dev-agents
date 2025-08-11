import os
import argparse
from pathlib import Path
from typing import List, Dict

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

try:
    from openai import OpenAI  # type: ignore
except Exception:  # optional
    OpenAI = None  # type: ignore

SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX")
SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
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


def embed_texts(chunks: List[str]) -> List[List[float]]:
    if not OPENAI_API_KEY or OpenAI is None:
        return []
    client = OpenAI(api_key=OPENAI_API_KEY)
    resp = client.embeddings.create(model=EMBED_MODEL, input=chunks)
    return [d.embedding for d in resp.data]  # type: ignore[attr-defined]


def chunk_text(text: str, max_chars: int = 2000, overlap: int = 200) -> List[str]:
    if not text:
        return []
    chunks: List[str] = []
    i = 0
    while i < len(text):
        chunks.append(text[i : i + max_chars])
        i += max_chars - overlap
    return chunks


def main():
    parser = argparse.ArgumentParser(description="Index a local repo into Azure AI Search")
    parser.add_argument("path", type=str, help="Path to repo root")
    parser.add_argument("--exts", nargs="*", default=[".md", ".py", ".ts", ".tsx", ".go", ".js"], help="File extensions")
    parser.add_argument("--batch", type=int, default=32, help="Batch size")
    args = parser.parse_args()

    client = SearchClient(SEARCH_ENDPOINT, SEARCH_INDEX, AzureKeyCredential(SEARCH_KEY))

    paths = iter_files(Path(args.path), args.exts)
    docs: List[Dict] = []
    for p in paths:
        text = read_text(p)
        for i, chunk in enumerate(chunk_text(text)):
            docs.append({
                "id": f"{p.as_posix()}#{i}",
                "path": p.as_posix(),
                "content": chunk,
            })

    # optional embeddings
    if OPENAI_API_KEY and OpenAI is not None:
        for i in range(0, len(docs), args.batch):
            batch = docs[i : i + args.batch]
            vectors = embed_texts([d["content"] for d in batch])
            for d, v in zip(batch, vectors):
                d["contentVector"] = v

    for i in range(0, len(docs), args.batch):
        batch = docs[i : i + args.batch]
        client.upload_documents(documents=batch)
        print(f"Uploaded {i + len(batch)} / {len(docs)}")


if __name__ == "__main__":
    main()