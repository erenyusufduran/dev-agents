import os
import json
import re
from typing import Any, Dict, Optional, List

try:
    from pymongo import MongoClient  # type: ignore
except Exception:  # optional
    MongoClient = None  # type: ignore


def _connect() -> Optional["MongoClient"]:  # type: ignore[override]
    uri = os.getenv("MONGODB_URI")
    if not uri or MongoClient is None:
        return None
    return MongoClient(uri)


essential_keys = {"org", "project", "repo", "rules"}


def _load_local_obj() -> Any:
    path = os.getenv("LOCAL_RULESET_PATH", "local_index/ruleset.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _load_local_rules_list() -> List[Dict[str, Any]]:
    data = _load_local_obj()
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("repos"), list):
        return data["repos"]
    return []


def _match_local_repo(org: str, project: str, repo: str) -> Dict[str, Any]:
    entries = _load_local_rules_list()
    for e in entries:
        repo_pat = e.get("repoPattern") or e.get("repo") or ".*"
        proj_pat = e.get("projectPattern") or e.get("project") or ".*"
        org_pat = e.get("orgPattern") or e.get("org") or ".*"
        try:
            if re.fullmatch(str(org_pat), org) and re.fullmatch(str(proj_pat), project) and re.fullmatch(str(repo_pat), repo):
                return e.get("rules", {})
        except re.error:
            continue
    return {}


def load_stack_rules(stack: str) -> Dict[str, Any]:
    """Load rules for a given technology stack from the local ruleset file.

    Supported shapes:
    - { "stacks": { "nestjs": {...}, "ts": {...}, "js": {...} } }
    - { "rulesByStack": { ... } }
    - { "js": {...}, "ts": {...}, "nestjs": {...} }
    - [ { "stack": "ts", "rules": {...} }, ... ]
    """
    data = _load_local_obj()
    if isinstance(data, dict):
        for key in ("stacks", "rulesByStack"):
            if isinstance(data.get(key), dict):
                rules = data[key].get(stack)
                if isinstance(rules, dict):
                    return rules
        # flat keys
        if isinstance(data.get(stack), dict):
            return data[stack]
    elif isinstance(data, list):
        for e in data:
            if str(e.get("stack", "")).lower() == stack and isinstance(e.get("rules"), dict):
                return e["rules"]
    return {}


def load_ruleset(org: str, project: str, repo: str) -> Dict[str, Any]:
    # Prefer stack-based local configuration; caller should merge/infer stack
    # This function remains for backward compatibility with repo-mapped entries
    rules = _match_local_repo(org, project, repo)
    if rules:
        return rules

    # 2) Mongo (optional)
    client = _connect()
    if client is None:
        return {}
    db_name = os.getenv("MONGODB_DB", "dev_agents")
    coll = client[db_name][os.getenv("MONGODB_RULESET_COLL", "rulesets")]

    doc: Optional[Dict[str, Any]] = coll.find_one({"org": org, "project": project, "repo": repo})
    if not doc:
        doc = coll.find_one({"org": org, "project": project, "repo": {"$in": ["*", "wildcard"]}})
    if not doc:
        doc = coll.find_one({"org": org, "project": {"$in": ["*", "wildcard"]}})

    return (doc or {}).get("rules", {})


def to_yaml(rules: Dict[str, Any]) -> str:
    try:
        import yaml  # type: ignore
        return yaml.safe_dump(rules, sort_keys=False)  # type: ignore
    except Exception:
        return str(rules)