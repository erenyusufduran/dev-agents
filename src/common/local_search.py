import os
import json
from pathlib import Path
from typing import List, Dict, Any

try:
    import numpy as np  # type: ignore
except Exception:
    np = None  # type: ignore

try:
    from rank_bm25 import BM25Okapi  # type: ignore
except Exception:
    BM25Okapi = None  # type: ignore

LOCAL_INDEX_DIR = os.getenv("LOCAL_INDEX_DIR", "local_index")


def _load_corpus() -> List[Dict[str, Any]]:
    corpus_path = Path(LOCAL_INDEX_DIR) / "corpus.jsonl"
    if not corpus_path.exists():
        return []
    docs: List[Dict[str, Any]] = []
    with corpus_path.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                docs.append(json.loads(line))
            except Exception:
                continue
    return docs


def _cosine(a: List[float], b: List[float]) -> float:
    if np is None:
        return 0.0
    va = np.array(a, dtype=float)
    vb = np.array(b, dtype=float)
    denom = (np.linalg.norm(va) * np.linalg.norm(vb)) or 1e-9
    return float(np.dot(va, vb) / denom)


def local_repo_search(query: str, top: int = 10) -> Dict[str, Any]:
    docs = _load_corpus()
    if not docs:
        return {"matches": []}

    # BM25 keyword ranking
    matches: List[Dict[str, Any]] = []
    if BM25Okapi is not None:
        tokenized = [d["content"].split() for d in docs]
        bm25 = BM25Okapi(tokenized)
        scores = bm25.get_scores(query.split())
        ranked = sorted(zip(docs, scores), key=lambda x: x[1], reverse=True)[:top * 3]
        for d, s in ranked:
            matches.append({"doc": d, "bm25": float(s)})
    else:
        # Fallback: simple contains score
        for d in docs:
            s = d["content"].lower().count(query.lower())
            if s:
                matches.append({"doc": d, "bm25": float(s)})
        matches = sorted(matches, key=lambda x: x["bm25"], reverse=True)[: top * 3]

    # Optional vector signal if vectors exist
    have_vecs = any("vector" in m["doc"] for m in matches)
    if have_vecs and np is not None:
        # Embed query by averaging closest doc vector as proxy if no query embedding stored
        # For simplicity, use the first vector as a stand-in centroid
        qv = None
        for m in matches:
            if "vector" in m["doc"]:
                qv = m["doc"]["vector"]
                break
        if qv is not None:
            for m in matches:
                dv = m["doc"].get("vector")
                m["vec"] = _cosine(qv, dv) if dv is not None else 0.0
        else:
            for m in matches:
                m["vec"] = 0.0
    else:
        for m in matches:
            m["vec"] = 0.0

    # Score fusion
    for m in matches:
        m["score"] = 0.8 * m["bm25"] + 0.2 * m["vec"]

    ranked_docs = [m["doc"] for m in sorted(matches, key=lambda x: x["score"], reverse=True)[:top]]
    out: List[Dict[str, Any]] = []
    for d in ranked_docs:
        out.append({
            "id": d.get("id"),
            "path": d.get("path"),
            "content": (d.get("content") or "")[:1600],
        })
    return {"matches": out}