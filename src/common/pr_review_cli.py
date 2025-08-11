import argparse
from dotenv import load_dotenv
from .pr_tool import list_open_prs, summarize_pr, comment_pr


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="List PRs and post approve/reject comments")
    sub = parser.add_subparsers(dest="cmd", required=True)

    ls = sub.add_parser("ls", help="List open PRs with task summary")

    approve = sub.add_parser("approve", help="Approve a PR by comment")
    approve.add_argument("pr_id", type=int)
    approve.add_argument("--note", type=str, default="LGTM ✅")

    reject = sub.add_parser("reject", help="Reject a PR by comment")
    reject.add_argument("pr_id", type=int)
    reject.add_argument("--reason", type=str, default="Please address outstanding tasks and issues. ❌")

    args = parser.parse_args()

    if args.cmd == "ls":
        prs = list_open_prs()
        for pr in prs:
            s = summarize_pr(pr)
            print(f"#{s['id']} {s['title']} [{s['source']} -> {s['target']}] by {s['author']} | tasks: {s['tasks_active']}/{s['tasks_total']} | {s['url']}")
        return

    if args.cmd == "approve":
        res = comment_pr(pr_id=args.pr_id, comment=args.note)
        print(res)
        return

    if args.cmd == "reject":
        res = comment_pr(pr_id=args.pr_id, comment=args.reason)
        print(res)
        return


if __name__ == "__main__":
    main()