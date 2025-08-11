import os
import time
import json
from typing import Dict, Any, List
from dotenv import load_dotenv

from .pr_tool import list_repositories, list_all_open_prs, fetch_file_content_on_branch
from .review_cycle import process_pr
from .ruleset_store import load_ruleset
from .logging_config import configure_logging

load_dotenv()

POLL_SEC = int(os.getenv("WATCHER_POLL_SEC", "60"))


def _infer_stack_from_pkg(pkg_json: Dict[str, Any]) -> str:
    deps = {
        **(pkg_json.get("dependencies") or {}),
        **(pkg_json.get("devDependencies") or {}),
    }
    keys = " ".join(deps.keys()).lower()
    if "@nestjs/" in keys or "nestjs" in keys:
        return "nestjs"
    if "typescript" in keys:
        return "ts"
    return "js"


def _read_package_json_for_repo(repo_name: str) -> Dict[str, Any]:
    # Try main/master without cloning
    content = fetch_file_content_on_branch("/package.json", "main") or fetch_file_content_on_branch("/package.json", "master")
    if not content:
        return {}
    try:
        return json.loads(content)
    except Exception:
        return {}


def _select_repos() -> List[str]:
    allow = os.getenv("WATCH_REPOS")  # comma-separated names or regex
    names: List[str] = []
    repos = list_repositories()
    if not allow:
        return [r["name"] for r in repos]
    import re
    pats = [p.strip() for p in allow.split(",") if p.strip()]
    for r in repos:
        n = r.get("name") or ""
        if any(re.fullmatch(p, n) for p in pats):
            names.append(n)
    return names


def run_once() -> None:
    configure_logging()
    org = os.getenv("AZDO_ORG", "")
    project = os.getenv("AZDO_PROJECT", "")

    # Project-level PR listing; then per-PR set AZDO_REPO_ID dynamically
    prs = list_all_open_prs()
    for pr in prs:
        repo = ((pr.get("repository") or {}).get("name") or "").strip()
        if not repo:
            continue
        os.environ["AZDO_REPO_ID"] = repo
        # Infer stack hints by reading package.json (optional)
        _ = _read_package_json_for_repo(repo)
        pr_id = int(pr.get("pullRequestId"))
        result = process_pr(repo, pr_id)
        print({"repo": repo, "pr": pr_id, **result})


def main() -> None:
    while True:
        run_once()
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()