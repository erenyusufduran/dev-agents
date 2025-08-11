import os
import base64
import json
from typing import Dict, Any, List, Optional

import requests
from dotenv import load_dotenv

# Ensure .env is loaded for CLI and library use
load_dotenv()


class OpenPrError(Exception):
    pass


def _can_use_azure_devops() -> bool:
    return all(
        bool(os.getenv(name))
        for name in [
            "AZDO_ORG",
            "AZDO_PROJECT",
            "AZDO_REPO_ID",
            "AZDO_PAT",
        ]
    )


def _azure_devops_api_base() -> str:
    org = os.environ["AZDO_ORG"].strip("/")
    project = os.environ["AZDO_PROJECT"].strip("/")
    return f"https://dev.azure.com/{org}/{project}/_apis"


def _azure_devops_auth() -> tuple[str, str]:
    # Azure DevOps PAT basic auth: username can be any non-empty string; PAT as password
    return ("pat", os.environ["AZDO_PAT"])  # type: ignore[return-value]


def list_open_prs() -> List[Dict[str, Any]]:
    """List active PRs for the configured repository (Azure DevOps only)."""
    if not _can_use_azure_devops():
        return []
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    # Use camel-case endpoint name per ADO docs
    url = f"{api}/git/repositories/{repo_id}/pullRequests?searchCriteria.status=active&api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps list PRs failed: {resp.status_code} {resp.text}")
    data = resp.json() or {}
    return data.get("value", [])


def list_repositories() -> List[Dict[str, Any]]:
    """List repositories in the configured project."""
    if not _can_use_azure_devops():
        return []
    api = _azure_devops_api_base()
    url = f"{api}/git/repositories?api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps list repositories failed: {resp.status_code} {resp.text}")
    return (resp.json() or {}).get("value", [])


def get_pr_work_item_ids(pr_id: int) -> List[int]:
    """Return Azure Boards work item IDs linked to the PR."""
    if not _can_use_azure_devops():
        return []
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}/workitems?api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        return []
    data = resp.json() or {}
    out: List[int] = []
    for wi in data.get("value", []) or []:
        try:
            out.append(int(wi.get("id")))
        except Exception:
            continue
    return out


def get_work_items(ids: List[int]) -> List[Dict[str, Any]]:
    """Fetch minimal details for multiple work items (title, description, acceptance criteria)."""
    if not _can_use_azure_devops() or not ids:
        return []
    api = _azure_devops_api_base()
    ids_s = ",".join(str(i) for i in ids)
    # Expand all to get fields like Microsoft.VSTS.Common.AcceptanceCriteria when present
    url = f"{api}/wit/workitems?ids={ids_s}&$expand=All&api-version=7.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        return []
    data = resp.json() or {}
    out: List[Dict[str, Any]] = []
    for it in data.get("value", []) or []:
        fields = it.get("fields", {})
        out.append({
            "id": it.get("id"),
            "title": fields.get("System.Title"),
            "description": fields.get("System.Description"),
            "acceptance": fields.get("Microsoft.VSTS.Common.AcceptanceCriteria")
        })
    return out


def get_pr_details_by_id(pr_id: int) -> Dict[str, Any]:
    """Project-level lookup for a PR by ID. Returns PR including repository info.

    Useful when AZDO_REPO_ID is unknown; caller can set it from the response.
    """
    api = _azure_devops_api_base()
    url = f"{api}/git/pullRequests/{pr_id}?api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps get PR by id failed: {resp.status_code} {resp.text}")
    return resp.json() or {}


def list_all_open_prs() -> List[Dict[str, Any]]:
    """List active PRs across all repositories in the project."""
    api = _azure_devops_api_base()
    url = f"{api}/git/pullRequests?searchCriteria.status=active&api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps list PRs (project) failed: {resp.status_code} {resp.text}")
    return (resp.json() or {}).get("value", [])


def get_pr_details(pr_id: int) -> Dict[str, Any]:
    """Get details for a pull request."""
    if not _can_use_azure_devops():
        return {}
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}?api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps get PR failed: {resp.status_code} {resp.text}")
    return resp.json()


def list_pr_threads(pr_id: int) -> List[Dict[str, Any]]:
    """List discussion threads for a PR (used to find tasks)."""
    if not _can_use_azure_devops():
        return []
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}/threads?api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps list threads failed: {resp.status_code} {resp.text}")
    data = resp.json() or {}
    return data.get("value", [])


def summarize_pr(pr: Dict[str, Any]) -> Dict[str, Any]:
    """Return a compact summary with task counts and basic info."""
    pr_id = int(pr.get("pullRequestId"))
    title = pr.get("title")
    author = (pr.get("createdBy") or {}).get("displayName")
    source = (pr.get("sourceRefName") or "").replace("refs/heads/", "")
    target = (pr.get("targetRefName") or "").replace("refs/heads/", "")

    tasks_total = 0
    tasks_active = 0
    try:
        threads = list_pr_threads(pr_id)
        for th in threads:
            for c in th.get("comments", []) or []:
                if str(c.get("commentType", "")).lower() == "task":
                    tasks_total += 1
                    if str(th.get("status", "active")).lower() == "active":
                        tasks_active += 1
    except Exception:
        pass

    return {
        "id": pr_id,
        "title": title,
        "author": author,
        "source": source,
        "target": target,
        "tasks_total": tasks_total,
        "tasks_active": tasks_active,
        "url": pr.get("_links", {}).get("web", {}).get("href"),
    }


def _azure_push_new_branch_with_file(
    repo_id: str,
    branch_name: str,
    base_branch: str,
    file_path: str,
    file_content: str,
    commit_message: str,
) -> Dict[str, Any]:
    api = _azure_devops_api_base()
    url = f"{api}/git/repositories/{repo_id}/pushes?api-version=7.1-preview.2"

    # Azure DevOps expects full ref names
    source_ref = f"refs/heads/{branch_name}"
    base_ref = f"refs/heads/{base_branch}"

    payload = {
        "refUpdates": [
            {
                "name": source_ref,
                "oldObjectId": "0000000000000000000000000000000000000000",
            }
        ],
        "commits": [
            {
                "comment": commit_message,
                "changes": [
                    {
                        "changeType": "add",
                        "item": {"path": f"/{file_path.lstrip('/')}"},
                        "newContent": {
                            "content": file_content,
                            "contentType": "rawtext",
                        },
                    }
                ],
                "parents": [],
                "baseRefName": base_ref,
            }
        ],
    }

    resp = requests.post(url, auth=_azure_devops_auth(), json=payload)
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps push failed: {resp.status_code} {resp.text}")
    return resp.json()


def _azure_create_pull_request(
    repo_id: str,
    branch_name: str,
    base_branch: str,
    title: str,
    description: str,
) -> Dict[str, Any]:
    api = _azure_devops_api_base()
    url = f"{api}/git/repositories/{repo_id}/pullRequests?api-version=7.1-preview.1"

    payload = {
        "sourceRefName": f"refs/heads/{branch_name}",
        "targetRefName": f"refs/heads/{base_branch}",
        "title": title,
        "description": description,
    }

    resp = requests.post(url, auth=_azure_devops_auth(), json=payload)
    if resp.status_code >= 300:
        raise OpenPrError(
            f"Azure DevOps PR create failed: {resp.status_code} {resp.text}"
        )
    return resp.json()


def _azure_create_pr_comment(repo_id: str, pr_id: int, content: str) -> Dict[str, Any]:
    api = _azure_devops_api_base()
    url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}/threads?api-version=7.1-preview.1"
    payload = {
        "comments": [
            {
                "parentCommentId": 0,
                "content": content,
                "commentType": "text",
            }
        ],
        "status": "active",
    }
    resp = requests.post(url, auth=_azure_devops_auth(), json=payload)
    if resp.status_code >= 300:
        raise OpenPrError(
            f"Azure DevOps PR comment failed: {resp.status_code} {resp.text}"
        )
    return resp.json()


def get_pr_changed_paths(pr_id: int) -> List[str]:
    """Return a list of file paths changed in a PR using the commits diff API.

    Falls back to empty list if the API shape differs.
    """
    if not _can_use_azure_devops():
        return []
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    # Get PR to extract base/target commits
    pr = get_pr_details(pr_id)
    base_commit = (pr.get("lastMergeTargetCommit") or {}).get("commitId")
    target_commit = (pr.get("lastMergeSourceCommit") or {}).get("commitId")

    # First try commit diff API
    if base_commit and target_commit:
        url = f"{api}/git/repositories/{repo_id}/diffs/commits?api-version=7.1-preview.1"
        body = {"baseVersion": base_commit, "targetVersion": target_commit}
        resp = requests.post(url, auth=_azure_devops_auth(), json=body)
        if resp.status_code < 300:
            data = resp.json() or {}
            changes = data.get("changes") or []
            paths: List[str] = []
            for ch in changes:
                item = ch.get("item") or {}
                p = item.get("path")
                if p:
                    paths.append(p)
            if paths:
                return paths

    # Fallback to iteration changes on the latest iteration
    iteration = get_pr_latest_iteration(pr_id) or 1
    ch_url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}/iterations/{iteration}/changes?api-version=7.1-preview.1"
    ch_resp = requests.get(ch_url, auth=_azure_devops_auth())
    if ch_resp.status_code >= 300:
        return []
    ch_data = ch_resp.json() or {}
    paths: List[str] = []
    for ch in ch_data.get("changes", []) or []:
        item = ch.get("item") or {}
        p = item.get("path")
        if p:
            paths.append(p)
    return paths


def get_pr_latest_iteration(pr_id: int) -> Optional[int]:
    if not _can_use_azure_devops():
        return None
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}/iterations?api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        return None
    data = resp.json() or {}
    iters = data.get("value") or []
    if not iters:
        return None
    return int(iters[-1].get("id"))


def get_iteration_changes(pr_id: int, iteration: Optional[int] = None) -> List[Dict[str, Any]]:
    """Return changes metadata for a PR iteration (paths, originals, changeType)."""
    if not _can_use_azure_devops():
        return []
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    it = iteration or get_pr_latest_iteration(pr_id) or 1
    url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}/iterations/{it}/changes?api-version=7.1-preview.1"
    resp = requests.get(url, auth=_azure_devops_auth())
    if resp.status_code >= 300:
        return []
    data = resp.json() or {}
    return data.get("changes", [])


def fetch_file_content_on_branch(path: str, branch: str) -> str:
    """Fetch the file content at a specific branch.
    Returns empty string on failure.
    """
    if not _can_use_azure_devops():
        return ""
    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    branches_to_try: List[str] = []
    if branch:
        branches_to_try.append(branch)
    # Try common defaults
    branches_to_try.extend(["main", "master"])

    for br in branches_to_try:
        url = (
            f"{api}/git/repositories/{repo_id}/items?path={requests.utils.quote(path)}"
            f"&includeContent=true&resolveLfs=true&versionDescriptor.versionType=branch"
            f"&versionDescriptor.version={br}&api-version=7.1-preview.1"
        )
        r = requests.get(url, auth=_azure_devops_auth())
        if r.status_code >= 300:
            continue
        j = r.json() or {}
        content = j.get("content")
        if content:
            return content
        dl = j.get("_links", {}).get("self", {}).get("href")
        if dl:
            r2 = requests.get(dl, auth=_azure_devops_auth())
            if r2.status_code < 300:
                try:
                    return r2.text
                except Exception:
                    continue
    return ""


def create_inline_comment(pr_id: int, path: str, line: int, comment: str, on_left: bool = False) -> Dict[str, Any]:
    """Create an inline comment at the given file path and line on the PR's latest iteration.

    Uses right-side (source) file coordinates.
    """
    if not _can_use_azure_devops():
        # local fallback
        os.makedirs("out_docs", exist_ok=True)
        with open(os.path.join("out_docs", f"pr_{pr_id}_inline.txt"), "a", encoding="utf-8") as f:
            f.write(f"{path}:{line} -> {comment}\n\n")
        return {"status": "local-inline", "pr_id": pr_id, "path": path, "line": line}

    api = _azure_devops_api_base()
    repo_id = os.environ["AZDO_REPO_ID"]
    iteration = get_pr_latest_iteration(pr_id) or 1
    url = f"{api}/git/repositories/{repo_id}/pullRequests/{pr_id}/threads?api-version=7.1-preview.1"
    context_key = "leftFileStart" if on_left else "rightFileStart"
    context_key_end = "leftFileEnd" if on_left else "rightFileEnd"

    payload = {
        "comments": [
            {
                "parentCommentId": 0,
                "content": comment,
                "commentType": "text",
            }
        ],
        "status": "active",
        "threadContext": {
            "filePath": path,
            context_key: {"line": int(line), "offset": 1},
            context_key_end: {"line": int(line), "offset": 1},
        },
        "properties": {},
        "publishedDate": None,
        "lastUpdatedDate": None,
        "isDeleted": False,
        "iterationContext": {"firstComparingIteration": 1, "secondComparingIteration": iteration},
    }
    resp = requests.post(url, auth=_azure_devops_auth(), json=payload)
    if resp.status_code >= 300:
        raise OpenPrError(f"Azure DevOps inline comment failed: {resp.status_code} {resp.text}")
    return resp.json()

def open_pr(
    repo: str,
    branch: str,
    path: str,
    content_md: str,
    title: str,
    message: str,
) -> Dict[str, Any]:
    """
    Creates a PR containing a new/updated Markdown file.

    - If Azure DevOps env is configured, it will create a new branch, add the file
      via a push, and open a PR using REST.
    - Otherwise, falls back to writing the content locally into `out_docs/` for inspection.

    Required env for Azure DevOps mode:
      - AZDO_ORG:        e.g., "myorg"
      - AZDO_PROJECT:    e.g., "MyProject"
      - AZDO_REPO_ID:    GUID or repo name recognized by ADO API
      - AZDO_PAT:        Personal Access Token with Code (Read/Write) and PR permissions
      - AZDO_BASE_BRANCH (optional, default: "main")
    """

    if not _can_use_azure_devops():
        os.makedirs("out_docs", exist_ok=True)
        safe_name = path.replace("/", "_")
        with open(os.path.join("out_docs", safe_name), "w", encoding="utf-8") as f:
            f.write(content_md)
        return {
            "status": "local-write-ok",
            "path": path,
            "note": "Azure DevOps env not configured. Wrote file locally.",
        }

    repo_id = os.environ["AZDO_REPO_ID"]
    base_branch = os.getenv("AZDO_BASE_BRANCH", "main")

    # Create a push that adds/updates the file on a new branch
    push_info = _azure_push_new_branch_with_file(
        repo_id=repo_id,
        branch_name=branch,
        base_branch=base_branch,
        file_path=path,
        file_content=content_md,
        commit_message=message or title,
    )

    # Open pull request
    pr_info = _azure_create_pull_request(
        repo_id=repo_id,
        branch_name=branch,
        base_branch=base_branch,
        title=title,
        description=message or title,
    )

    pr_url = pr_info.get("_links", {}).get("web", {}).get("href")

    return {
        "status": "pr-opened",
        "repository": repo,
        "branch": branch,
        "path": path,
        "pr_id": pr_info.get("pullRequestId"),
        "pr_url": pr_url,
        "push_id": push_info.get("pushId"),
    }


def comment_pr(pr_id: int, comment: str) -> Dict[str, Any]:
    """Add a top-level text comment to a pull request.

    If Azure DevOps env is not configured, writes to `out_docs/pr_<id>_comments.txt` locally.
    """
    if not _can_use_azure_devops():
        os.makedirs("out_docs", exist_ok=True)
        log_path = os.path.join("out_docs", f"pr_{pr_id}_comments.txt")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(comment + "\n\n")
        return {"status": "local-comment", "pr_id": pr_id, "path": log_path}

    repo_id = os.environ["AZDO_REPO_ID"]
    info = _azure_create_pr_comment(repo_id=repo_id, pr_id=pr_id, content=comment)
    web_url = info.get("_links", {}).get("self", {}).get("href")
    return {"status": "comment-added", "pr_id": pr_id, "thread_id": info.get("id"), "url": web_url}