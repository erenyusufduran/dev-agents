import argparse
import os
from pathlib import Path
from dotenv import load_dotenv
from .pr_tool import open_pr


def main():
    # Load .env automatically for convenience
    load_dotenv()
    parser = argparse.ArgumentParser(description="Open a PR by adding/updating a Markdown file")
    parser.add_argument("branch", type=str, help="Branch to create (e.g., demo-docs-YYYYMMDD)")
    parser.add_argument("path", type=str, help="Repo-relative path for the markdown file (e.g., docs/overview.md)")
    parser.add_argument("title", type=str, help="PR title")
    parser.add_argument("--message", type=str, default="", help="PR description/commit message")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--content", type=str, help="Markdown content string")
    group.add_argument("--from-file", type=str, help="Path to a local markdown file to upload")
    parser.add_argument("--repo", type=str, default="", help="Repo label for return object; not used by API")
    args = parser.parse_args()

    if args.from_file:
        content_md = Path(args.from_file).read_text(encoding="utf-8")
    else:
        content_md = args.content

    result = open_pr(
        repo=args.repo or os.getenv("AZDO_REPO_ID", "unknown-repo"),
        branch=args.branch,
        path=args.path,
        content_md=content_md,
        title=args.title,
        message=args.message or args.title,
    )

    print(result)


if __name__ == "__main__":
    main()