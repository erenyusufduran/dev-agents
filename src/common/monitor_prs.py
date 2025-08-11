import argparse
import json
import os
import time
from typing import Dict, Set

from dotenv import load_dotenv
from .pr_tool import list_open_prs, comment_pr, summarize_pr
from .ai_reviewer import review_pr
from .logging_config import configure_logging
import logging


STATE_FILE = os.getenv("PR_MONITOR_STATE", ".pr_monitor_state.json")


def load_state() -> Dict[str, Set[int]]:
    if not os.path.exists(STATE_FILE):
        return {"commented": set()}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        commented = set(int(x) for x in data.get("commented", []))
        return {"commented": commented}
    except Exception:
        return {"commented": set()}


def save_state(state: Dict[str, Set[int]]) -> None:
    data = {"commented": sorted(list(state.get("commented", set())))}
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def monitor(
    interval: int,
    once: bool,
    template: str,
    auto_review: bool,
    approve_note: str,
    reject_note: str,
    approve_note_file: str | None,
    reject_note_file: str | None,
    only_pr_id: int | None,
    use_ai: bool,
) -> None:
    configure_logging()
    load_dotenv()
    log = logging.getLogger("monitor_prs")

    state = load_state()

    while True:
        prs = list_open_prs() or []
        if only_pr_id is not None:
            prs = [p for p in prs if int(p.get("pullRequestId")) == only_pr_id]
        if not prs:
            log.info("No active PRs found")
        for pr in prs:
            pr_id = int(pr.get("pullRequestId"))
            if pr_id in state["commented"]:
                continue
            if auto_review:
                s = summarize_pr(pr)
                has_active_tasks = (s.get("tasks_active") or 0) > 0
                # Choose template source (file > inline)
                if has_active_tasks:
                    if reject_note_file and os.path.exists(reject_note_file):
                        comment = Path(reject_note_file).read_text(encoding="utf-8")
                    else:
                        comment = reject_note
                else:
                    if approve_note_file and os.path.exists(approve_note_file):
                        comment = Path(approve_note_file).read_text(encoding="utf-8")
                    else:
                        comment = approve_note
            elif use_ai:
                try:
                    ai = review_pr(pr_id)
                    comment = ai.get("review_markdown") or "AI review unavailable."
                except Exception as e:
                    log.exception("AI review failed: %s", e)
                    continue
            else:
                # Render from template
                title = pr.get("title") or ""
                created_by = (pr.get("createdBy") or {}).get("displayName", "")
                target = (pr.get("targetRefName") or "").replace("refs/heads/", "")
                source = (pr.get("sourceRefName") or "").replace("refs/heads/", "")
                comment = template.format(
                    pr_id=pr_id,
                    title=title,
                    author=created_by,
                    source=source,
                    target=target,
                )
            try:
                res = comment_pr(pr_id=pr_id, comment=comment)
                log.info("Commented PR %s: %s", pr_id, res.get("status"))
                state["commented"].add(pr_id)
                save_state(state)
            except Exception as e:
                log.exception("Failed commenting PR %s: %s", pr_id, e)
        if once:
            break
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description="Monitor Azure DevOps PRs and auto-comment once per PR")
    parser.add_argument("--interval", type=int, default=60, help="Polling interval in seconds")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit")
    parser.add_argument(
        "--template",
        type=str,
        default=(
            "Thanks @{author} for PR #{pr_id}: '{title}'.\n\n"
            "Source: {source} -> Target: {target}\n\n"
            "The docs/dev agents will review and follow up."
        ),
        help="Comment template with placeholders: {pr_id},{title},{author},{source},{target}",
    )
    parser.add_argument("--auto-review", action="store_true", help="If set, comment approve/reject based on active tasks")
    parser.add_argument("--approve-note", type=str, default="")
    parser.add_argument("--reject-note", type=str, default="")
    parser.add_argument("--approve-note-file", type=str, default=None, help="Path to a Markdown file for approve note")
    parser.add_argument("--reject-note-file", type=str, default=None, help="Path to a Markdown file for reject note")
    parser.add_argument("--pr-id", type=int, default=None, help="Only handle this PR id")
    parser.add_argument("--use-ai", action="store_true", help="Use AI reviewer to generate structured comment")
    args = parser.parse_args()
    monitor(
        interval=args.interval,
        once=args.once,
        template=args.template,
        auto_review=args.auto_review,
        approve_note=args.approve_note,
        reject_note=args.reject_note,
        approve_note_file=args.approve_note_file,
        reject_note_file=args.reject_note_file,
        only_pr_id=args.pr_id,
        use_ai=args.use_ai,
    )


if __name__ == "__main__":
    main()