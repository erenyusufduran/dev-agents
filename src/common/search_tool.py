import os
from typing import List, Dict, Any, Optional
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

try:
    from openai import OpenAI  # type: ignore
except Exception:  # pragma: no cover - optional dep
    OpenAI = None  # type: ignore

try:
    from .local_search import local_repo_search  # type: ignore
except Exception:
    local_repo_search = None  # type: ignore

SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX")
SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
LOCAL_INDEX_DIR = os.getenv("LOCAL_INDEX_DIR", "local_index")


def _get_client() -> SearchClient:
    return SearchClient(SEARCH_ENDPOINT, SEARCH_INDEX, AzureKeyCredential(SEARCH_KEY))


def _embed(texts: List[str]) -> Optional[List[List[float]]]:
    if not OPENAI_API_KEY or OpenAI is None:
        return None
    client = OpenAI(api_key=OPENAI_API_KEY)
    resp = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [d.embedding for d in resp.data]  # type: ignore[attr-defined]


def repo_search(query: str, top: int = 10, cite: bool = True) -> Dict[str, Any]:
    # Prefer Azure Search if configured
    if SEARCH_ENDPOINT and SEARCH_INDEX and SEARCH_KEY:
        sc = _get_client()
        vectors: Optional[List[List[float]]] = _embed([query])
        if vectors:
            results = sc.search(
                search_text=query,
                top=top,
                vector_queries=[{"kind": "vector", "vector": vectors[0], "kNearestNeighborsCount": top, "fields": "contentVector"}],
            )
        else:
            results = sc.search(search_text=query, top=top)

        out: List[Dict[str, Any]] = []
        for r in results:
            item = {
                "id": r.get("id"),
                "path": r.get("path"),
                "content": (r.get("content") or "")[:1600]
            }
            if cite:
                item["_score"] = getattr(r, "@search.score", None)
            out.append(item)
        return {"matches": out}

    # Fallback to local search if available
    if local_repo_search is not None and os.path.exists(LOCAL_INDEX_DIR):
        return local_repo_search(query=query, top=top)

    return {"matches": []}