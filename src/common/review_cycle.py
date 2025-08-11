import os
import json
from typing import Dict, Any, List
from .logging_config import configure_logging
from .pr_tool import get_pr_details, list_pr_threads, comment_pr
from .ai_reviewer import review_pr

STATE_PATH = os.getenv("AI_REVIEW_STATE", ".ai_review_state.json")
MARKER = os.getenv("AI_REVIEW_MARKER", "[AI-REVIEW]")


def _load_state() -> Dict[str, Any]:
    if not os.path.exists(STATE_PATH):
        return {}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_state(state: Dict[str, Any]) -> None:
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def _has_marker_comment(pr_id: int) -> bool:
    try:
        for th in list_pr_threads(pr_id):
            for c in th.get("comments", []) or []:
                text = (c.get("content") or "").lower()
                if MARKER.lower() in text:
                    return True
    except Exception:
        return False
    return False


def _compose_comment(pr_id: int, commit_id: str, review: Dict[str, Any]) -> str:
    verdict = review.get("verdict") or "Unknown"
    header = f"{MARKER} PR #{pr_id} | commit {commit_id[:7]} | Sonuç: {verdict}\n\n"
    body = review.get("review_markdown") or ""
    return header + body


def process_pr(repo: str, pr_id: int) -> Dict[str, Any]:
    configure_logging()
    pr = get_pr_details(pr_id)
    commit = ((pr.get("lastMergeSourceCommit") or {}).get("commitId") or
              (pr.get("lastMergeCommit") or {}).get("commitId") or "")

    state = _load_state()
    key = f"{repo}:{pr_id}"
    last = (state.get(key) or {}).get("commit")

    needs_review = (not _has_marker_comment(pr_id)) or (commit and commit != last)
    if not needs_review:
        return {"skipped": True, "reason": "no changes since last review"}

    result = review_pr(pr_id)
    comment_text = _compose_comment(pr_id, commit or "", result)
    posted = comment_pr(pr_id=pr_id, comment=comment_text)

    state[key] = {"commit": commit, "verdict": result.get("verdict")}
    _save_state(state)

    return {"posted": posted, "verdict": result.get("verdict")}