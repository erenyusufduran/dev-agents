import argparse
import os
import json
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Dict, List, Any
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

from .local_index import chunk_text

load_dotenv()

LOCAL_INDEX_DIR = os.getenv("LOCAL_INDEX_DIR", "local_index")


def parse_repo_url(repo_url: str) -> Dict[str, str]:
    # Expected forms:
    # - https://dev.azure.com/{org}/{project}/_git/{repo}
    # - https://{org}@dev.azure.com/{org}/{project}/_git/{repo}
    u = urlparse(repo_url)
    parts = [p for p in u.path.split("/") if p]
    # Remove possible org at userinfo
    netloc_parts = u.netloc.split("@")
    netloc = netloc_parts[-1]
    if "dev.azure.com" not in netloc or len(parts) < 4:
        raise ValueError("Unsupported Azure DevOps repo URL format")
    # path: /{org}/{project}/_git/{repo}
    org = parts[0]
    project = parts[1]
    if parts[2] != "_git":
        raise ValueError("Expected '_git' segment in repo URL")
    repo = parts[3]
    return {"org": org, "project": project, "repo": repo}


def ado_api_base(org: str, project: str) -> str:
    return f"https://dev.azure.com/{org}/{project}/_apis"


def ado_auth(pat: str | None = None) -> tuple[str, str]:
    pat = pat or os.getenv("AZDO_PAT")
    if not pat:
        raise RuntimeError("Missing AZDO_PAT; pass --pat or set env AZDO_PAT")
    return ("pat", pat)


def list_items(org: str, project: str, repo: str, branch: str, pat: str | None) -> List[Dict[str, Any]]:
    base = ado_api_base(org, project)
    # We first request metadata list (paths)
    url = (
        f"{base}/git/repositories/{repo}/items"
        f"?recursionLevel=Full&includeContentMetadata=true"
        f"&versionDescriptor.versionType=branch&versionDescriptor.version={branch}"
        f"&api-version=7.1-preview.1"
    )
    resp = requests.get(url, auth=ado_auth(pat))
    if resp.status_code >= 300:
        raise RuntimeError(f"List items failed: {resp.status_code} {resp.text}")
    data = resp.json() or {}
    return data.get("value", [])


def fetch_content(org: str, project: str, repo: str, path: str, branch: str, pat: str | None) -> str:
    base = ado_api_base(org, project)
    url = (
        f"{base}/git/repositories/{repo}/items"
        f"?path={requests.utils.quote(path)}&includeContent=true&resolveLfs=true"
        f"&versionDescriptor.versionType=branch&versionDescriptor.version={branch}"
        f"&api-version=7.1-preview.1"
    )
    r = requests.get(url, auth=ado_auth(pat))
    if r.status_code >= 300:
        return ""
    j = r.json() or {}
    # Azure may return content or contentMetadata + downloadUrl
    content = j.get("content")
    if content:
        return content
    download_url = j.get("_links", {}).get("self", {}).get("href")
    if download_url:
        r2 = requests.get(download_url, auth=ado_auth(pat))
        if r2.status_code < 300:
            try:
                return r2.text
            except Exception:
                return ""
    return ""
def _index_from_dir(root: Path, exts: List[str], out_file: Path) -> int:
    count = 0
    with out_file.open("w", encoding="utf-8") as f:
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            if exts and not any(p.name.endswith(e) for e in exts):
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            rel = p.relative_to(root).as_posix()
            for i, chunk in enumerate(chunk_text(text)):
                rec = {"id": f"git:{rel}#{i}", "path": f"/{rel}", "content": chunk}
                f.write(json.dumps(rec) + "\n")
                count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description="Index an Azure DevOps repo (no clone) into local index")
    parser.add_argument("repo_url", type=str, help="ADO repo URL (https://dev.azure.com/.../_git/... or SSH git@ssh.dev.azure.com:v3/...)")
    parser.add_argument("--branch", type=str, default="main", help="Branch name (default: main)")
    parser.add_argument("--exts", nargs="*", default=[".md", ".py", ".ts", ".tsx", ".go", ".js"], help="File extensions to include")
    parser.add_argument("--max-bytes", type=int, default=1024*1024, help="Skip files larger than this size")
    parser.add_argument("--pat", type=str, default=None, help="Azure DevOps PAT; if omitted, uses AZDO_PAT env")
    args = parser.parse_args()

    out_dir = Path(LOCAL_INDEX_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    corpus_path = out_dir / "corpus.jsonl"

    # SSH mode: git@ssh.dev.azure.com or ssh://
    if args.repo_url.startswith("git@") or args.repo_url.startswith("ssh://"):
        tmpdir = Path(tempfile.mkdtemp(prefix="ado_idx_"))
        try:
            # Shallow, single-branch clone
            subprocess.run([
                "git", "clone", "--depth", "1", "--single-branch", "--branch", args.branch,
                args.repo_url, str(tmpdir)
            ], check=True)
            count = _index_from_dir(tmpdir, args.exts, corpus_path)
            print(f"Indexed {count} chunks into {corpus_path}")
            return
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    # HTTP(S) mode via REST + PAT
    parts = parse_repo_url(args.repo_url)
    org = parts["org"]
    project = parts["project"]
    repo = parts["repo"]
    items = list_items(org, project, repo, args.branch, args.pat)

    count = 0
    with corpus_path.open("w", encoding="utf-8") as f:
        for it in items:
            if it.get("isFolder"):
                continue
            path = it.get("path") or ""
            if not path:
                continue
            if args.exts and not any(path.endswith(e) for e in args.exts):
                continue
            size = it.get("size") or 0
            if size and size > args.max_bytes:
                continue
            content = fetch_content(org, project, repo, path, args.branch, args.pat)
            if not content:
                continue
            for i, chunk in enumerate(chunk_text(content)):
                rec = {"id": f"ado:{repo}:{path}#{i}", "path": path, "content": chunk}
                f.write(json.dumps(rec) + "\n")
                count += 1
    print(f"Indexed {count} chunks into {corpus_path}")


if __name__ == "__main__":
    main()