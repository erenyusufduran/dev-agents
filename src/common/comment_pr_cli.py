import argparse
from dotenv import load_dotenv
from .pr_tool import comment_pr


def main():
    # Load .env automatically for convenience
    load_dotenv()
    parser = argparse.ArgumentParser(description="Post a comment to an existing PR")
    parser.add_argument("pr_id", type=int, help="Pull Request ID")
    parser.add_argument("comment", type=str, help="Comment text")
    args = parser.parse_args()

    result = comment_pr(pr_id=args.pr_id, comment=args.comment)
    print(result)


if __name__ == "__main__":
    main()