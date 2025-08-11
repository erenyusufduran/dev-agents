import os
import logging
from typing import Dict, Any, List
from dotenv import load_dotenv

try:
    from openai import OpenAI  # type: ignore
except Exception:
    OpenAI = None  # type: ignore

from .pr_tool import (
    get_pr_details,
    list_pr_threads,
    get_pr_changed_paths,
    fetch_file_content_on_branch,
    create_inline_comment,
    get_iteration_changes,
    get_pr_work_item_ids,
    get_work_items,
)
from .ruleset_store import load_ruleset, load_stack_rules, to_yaml
from .logging_config import configure_logging

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("REVIEW_MODEL", "gpt-4o-mini")
LANG = os.getenv("REVIEW_LANGUAGE", "tr")  # default Turkish
MAX_CONFIG_BYTES = 4000

logger = logging.getLogger("ai_reviewer")


def _infer_stack(config_blobs: Dict[str, str], rules: Dict[str, Any]) -> str:
    # Priority: explicit ruleset field
    stack = (rules.get("stack") if isinstance(rules, dict) else None) or ""
    s = str(stack).lower()
    if s in {"js", "vanillajs", "ts", "typescript", "nestjs"}:
        return s
    # Infer from configs
    if "nestjs" in " ".join(config_blobs.values()).lower():
        return "nestjs"
    if "typescript" in (config_blobs.get("package.json", "")) or config_blobs.get("tsconfig.json"):
        return "ts"
    return "js"


def _stack_guidance(stack: str) -> str:
    if stack == "nestjs":
        return (
            "- NestJS modülerlik: Her alan için Module-Controller-Service-Repository ayrımı.\n"
            "- Bağımlılıkların Module içinde provider olarak tanımlanması, döngüsel bağımlılıklardan kaçınma.\n"
            "- Service iş mantığı; Repository veri erişimi. Controller ince kalmalı.\n"
            "- DTO/Validation Pipes kullanımı ve guard/interceptor yapıları.\n"
        )
    if stack in {"ts", "typescript"}:
        return (
            "- TypeScript kuralları: any kullanımından kaçın, tipleri daralt.\n"
            "- Servis katmanı prensibi: İş mantığı serviste, IO/HTTP katmanı ince.\n"
            "- Testler: yeni/karmaşık mantık için birim testleri.\n"
        )
    # vanilla JS
    return (
        "- VanillaJS standartları: undefined referansları ve hoisting’e dikkat; null/undefined kontrolleri ekle.\n"
        "- ESLint standart hatalarına odaklan; console.* / debugger bırakma.\n"
        "- Ayrık modül yapıları; global sızıntılardan kaçın.\n"
    )


def _build_prompt(
    pr: Dict[str, Any],
    files: List[str],
    tasks_active: int,
    tasks_total: int,
    samples: Dict[str, str],
    config_blobs: Dict[str, str],
    rules: Dict[str, Any],
) -> str:
    title = pr.get("title", "")
    desc = pr.get("description", "") or pr.get("descriptionHtml", "") or ""
    author = (pr.get("createdBy") or {}).get("displayName", "")
    source = (pr.get("sourceRefName") or "").replace("refs/heads/", "")
    target = (pr.get("targetRefName") or "").replace("refs/heads/", "")

    files_list = "\n".join(f"- {p}" for p in files[:100])

    # Attach short code samples for better line targeting
    sample_blocks = []
    for p, content in list(samples.items())[:20]:
        snippet = content[:2000]
        sample_blocks.append(f"```{p}\n{snippet}\n```")
    code_samples = "\n\n".join(sample_blocks)

    # Attach important project configs for ESLint/TS/test awareness
    cfg_blocks = []
    for p, content in config_blobs.items():
        snippet = content[:MAX_CONFIG_BYTES]
        cfg_blocks.append(f"```{p}\n{snippet}\n```")
    cfg_samples = "\n\n".join(cfg_blocks)

    rules_yaml = to_yaml(rules) if rules else ""
    stack = _infer_stack(config_blobs, rules)
    stack_notes = _stack_guidance(stack)

    return f"""
You are a senior code reviewer. Produce a concise Markdown review for a PR and propose up to 5 inline comments.
- Write in language code: {LANG}.
- Apply the repository ruleset and project configuration below.
- Stack focus: {stack} \n{stack_notes}
--- RULESET (YAML) ---
{rules_yaml}
--- END RULESET ---

PR:
- Title: {title}
- Author: {author}
- Branch: {source} -> {target}
- ADO tasks: active {tasks_active} / total {tasks_total}

Changed files:
{files_list}

Relevant snippets (path fenced in the code block header):
{code_samples}

Project config files (for lints/build/tests context):
{cfg_samples}

Return a single JSON object with fields:
- review_markdown: string (rich Markdown in {LANG})
- inline: array of objects with fields: path (string), line (1-based int), comment (string in {LANG})
- doc_plan: array of short bullet strings for documentation to add
- test_plan: array of short bullet strings for tests to add
- If certain rules are violated, ensure at least one inline or action points them out.
- Limit inline to max 5 entries.
"""


def _parse_verdict(text: str, fallback_changes_requested: bool) -> str:
    t = (text or "").lower()
    approved_signals = ["approved", "onay", "onaylandi", "onaylandı", "lgtm"]
    changes_signals = ["changes requested", "degisiklik", "değişiklik", "revize", "düzenleme", "reject"]
    if any(s in t for s in changes_signals):
        return "Changes Requested"
    if any(s in t for s in approved_signals):
        return "Approved"
    return "Changes Requested" if fallback_changes_requested else "Approved"


def review_pr(pr_id: int) -> Dict[str, Any]:
    if not OPENAI_API_KEY or OpenAI is None:
        return {"error": "OPENAI_API_KEY not set or openai package missing"}

    configure_logging()

    pr = get_pr_details(pr_id)
    tasks_total = 0
    tasks_active = 0
    for th in list_pr_threads(pr_id):
        for c in th.get("comments", []) or []:
            if str(c.get("commentType", "")).lower() == "task":
                tasks_total += 1
                if str(th.get("status", "active")).lower() == "active":
                    tasks_active += 1

    files = get_pr_changed_paths(pr_id)
    # Fetch short file samples from source branch for line context
    source_branch = (pr.get("sourceRefName") or "").replace("refs/heads/", "")
    samples: Dict[str, str] = {}
    for p in files[:20]:
        samples[p] = fetch_file_content_on_branch(p, source_branch)

    # Fetch project configs for lint/test context
    candidate_configs = [
        "package.json",
        "tsconfig.json",
        ".eslintrc.json",
        ".eslintrc.js",
        "eslint.config.js",
        "jest.config.js",
        "vitest.config.ts",
        ".prettierrc",
        ".ai-review.yml",
        ".cursor/config.yaml",
    ]
    config_blobs: Dict[str, str] = {}
    for cfg in candidate_configs:
        content = fetch_file_content_on_branch(cfg, source_branch)
        if not content:
            content = fetch_file_content_on_branch(cfg, "main")
        if not content:
            content = fetch_file_content_on_branch(cfg, "master")
        if content:
            config_blobs[cfg] = content

    # Load ruleset for this repo
    org = os.getenv("AZDO_ORG", "")
    project = os.getenv("AZDO_PROJECT", "")
    repo_name = os.getenv("AZDO_REPO_ID", "")
    rules = load_ruleset(org, project, repo_name)

    # If stack is present, merge stack-level rules from local stacks into repo rules
    # Repo rules take precedence
    stack_hint = rules.get("stack") if isinstance(rules, dict) else None
    if not stack_hint:
        # Try inferring from configs when not provided
        stack_hint = _infer_stack(config_blobs, rules)
    stack_rules = load_stack_rules(str(stack_hint or "").lower()) if stack_hint else {}
    merged_rules = {**(stack_rules or {}), **(rules or {})}

    # Pull related user story / work items to enrich context
    story_context = ""
    try:
        wi_ids = get_pr_work_item_ids(pr_id)
        wis = get_work_items(wi_ids)
        if wis:
            import yaml as _yaml  # type: ignore
            story_context = _yaml.safe_dump(wis, sort_keys=False)
    except Exception:
        story_context = ""

    # Extend prompt with user story details when available
    prompt = _build_prompt(pr, files, tasks_active, tasks_total, samples, config_blobs, merged_rules)
    if story_context:
        prompt += f"\n\n--- USER STORY CONTEXT (Azure Boards) ---\n{story_context}\n--- END USER STORY ---\n"
    logger.debug(
        "AI inline review request | pr_id=%s model=%s lang=%s files=%s tasks_active=%s tasks_total=%s",
        pr_id, MODEL, LANG, len(files), tasks_active, tasks_total,
    )
    logger.debug("Prompt preview (first 1200 chars):\n%s", prompt[:1200])

    client = OpenAI(api_key=OPENAI_API_KEY)
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=1100,
        response_format={"type": "json_object"},
    )

    text = resp.choices[0].message.content or "{}"  # type: ignore[index]
    logger.debug("AI response (first 1200 chars):\n%s", text[:1200])

    try:
        import json
        data = json.loads(text)
    except Exception:
        data = {"review_markdown": text, "inline": []}

    review_md = data.get("review_markdown") or ""
    inline = data.get("inline") or []
    # Optionally append doc/test plan into the review markdown for visibility
    doc_plan = data.get("doc_plan") or []
    test_plan = data.get("test_plan") or []
    if (doc_plan or test_plan) and review_md:
        add = []
        if doc_plan:
            add.append("\n\n## Dokümantasyon Planı\n" + "\n".join(f"- {i}" for i in doc_plan))
        if test_plan:
            add.append("\n\n## Test Planı\n" + "\n".join(f"- {i}" for i in test_plan))
        review_md = review_md + "".join(add)

    # Post inline comments (best effort). If the file was renamed/moved, Azure UI shows "file no longer exists".
    # To reduce that, map to current iteration paths when possible.
    iteration = get_iteration_changes(pr_id)
    path_map = {}
    for ch in iteration:
        item = ch.get("item") or {}
        cur = item.get("path")
        orig = item.get("originalPath") or cur
        if cur and orig:
            path_map[orig] = cur
            path_map[cur] = cur

    # Post inline comments
    posted_inline: List[Dict[str, Any]] = []
    for item in inline[:5]:
        raw_path = item.get("path")
        line = item.get("line")
        comment = item.get("comment")
        if not raw_path or not line or not comment:
            continue
        path = path_map.get(raw_path, raw_path)
        try:
            res = create_inline_comment(pr_id=pr_id, path=path, line=int(line), comment=comment)
            posted_inline.append({"path": path, "line": line, "status": res.get("status", "ok")})
        except Exception as e:
            logger.exception("Failed to post inline comment for %s:%s - %s", path, line, e)

    verdict = _parse_verdict(review_md, fallback_changes_requested=(tasks_active > 0))
    logger.info("AI review verdict for PR %s: %s; inline_posted=%s", pr_id, verdict, len(posted_inline))

    return {
        "pr_id": pr_id,
        "tasks_active": tasks_active,
        "tasks_total": tasks_total,
        "review_markdown": review_md,
        "verdict": verdict,
        "inline_posted": posted_inline,
    }