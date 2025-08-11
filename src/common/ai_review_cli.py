import argparse
from dotenv import load_dotenv
from .ai_reviewer import review_pr
from .pr_tool import get_pr_details_by_id
from .pr_tool import comment_pr


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="AI-based PR review and comment")
    parser.add_argument("pr_id", type=int)
    args = parser.parse_args()

    # Ensure AZDO_REPO_ID matches the PR’s repo; set dynamically if needed
    try:
        pr = get_pr_details_by_id(args.pr_id)
        repo = ((pr.get("repository") or {}).get("name") or "").strip()
        if repo:
            os.environ["AZDO_REPO_ID"] = repo
    except Exception:
        pass

    result = review_pr(args.pr_id)
    if "error" in result:
        print(result)
        return

    md = result["review_markdown"]
    post = comment_pr(pr_id=args.pr_id, comment=md)
    print({"posted": post, "verdict": result["verdict"]})


if __name__ == "__main__":
    main()