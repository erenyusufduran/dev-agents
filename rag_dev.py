#!/usr/bin/env python3
"""
RAG-Powered Development Agent CLI

Simple interface for RAG-powered code generation with automatic test creation.

Usage:
    # Index a repository
    python rag_dev.py index /path/to/repo

    # Generate a feature
    python rag_dev.py feature "Add user authentication with JWT"

    # Generate feature with automatic PR
    python rag_dev.py feature "Add CSV export to reports" --auto-pr

    # Analyze test patterns
    python rag_dev.py analyze-tests /path/to/repo
"""

import os
import sys
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Load environment
load_dotenv()


def check_env():
    """Check if required environment variables are set."""
    required = [
        "AZURE_AIFOUNDRY_PROJECT_ENDPOINT",
        "AZURE_OPENAI_DEPLOYMENT"
    ]

    missing = [var for var in required if not os.getenv(var)]

    if missing:
        print("ERROR: Missing required environment variables:")
        for var in missing:
            print(f"  - {var}")
        print("\nPlease set these in your .env file or environment.")
        print("See .env.example for reference.")
        return False

    return True


def cmd_index(args):
    """Index a repository for RAG."""
    from src.common.enhanced_index import create_enhanced_index

    print(f"Indexing repository: {args.repo_path}")

    # Override output directory if specified
    if args.output:
        os.environ["LOCAL_INDEX_DIR"] = args.output

    stats = create_enhanced_index(
        repo_path=args.repo_path,
        extensions=args.exts,
        include_embeddings=not args.no_embeddings,
        batch_size=args.batch
    )

    print("\nRepository indexed successfully!")
    print(f"Total documents: {stats['total_documents']}")
    print(f"Output directory: {stats['output_dir']}")


def cmd_feature(args):
    """Generate a feature with tests."""
    if not check_env():
        sys.exit(1)

    from src.feature_agent import run_feature_request

    print("Starting feature development agent...")
    print(f"Feature: {args.description}")

    if args.auto_pr:
        print("Note: Will automatically create PR after implementation")

    result = run_feature_request(
        feature_request=args.description,
        auto_pr=args.auto_pr,
        interactive=not args.quiet
    )

    if args.quiet:
        print(result)


def cmd_analyze_tests(args):
    """Analyze test patterns in a repository."""
    from src.common.test_analyzer import TestPatternDetector
    import json

    print(f"Analyzing test patterns in: {args.repo_path}")

    analysis = TestPatternDetector.analyze_directory(args.repo_path)

    print("\n" + "="*60)
    print("TEST ANALYSIS RESULTS")
    print("="*60)
    print(f"\nTest Framework: {analysis.framework.name}")
    print(f"Confidence: {analysis.framework.confidence:.2%}")
    print(f"\nTotal Test Files: {analysis.statistics['total_test_files']}")
    print(f"\nConventions:")
    print(f"  File Patterns: {', '.join(analysis.conventions.file_patterns)}")
    print(f"  Naming Patterns: {', '.join(analysis.conventions.naming_patterns)}")
    print(f"  Directory Structure: {analysis.conventions.directory_structure}")

    print(f"\nTop Patterns Found:")
    for pattern in analysis.patterns[:5]:
        print(f"  - {pattern.name} ({pattern.pattern_type}): {pattern.frequency} occurrences")

    if args.output:
        output_dict = {
            "framework": {
                "name": analysis.framework.name,
                "confidence": analysis.framework.confidence
            },
            "conventions": {
                "file_patterns": analysis.conventions.file_patterns,
                "naming_patterns": analysis.conventions.naming_patterns,
                "directory_structure": analysis.conventions.directory_structure
            },
            "patterns": [
                {
                    "type": p.pattern_type,
                    "name": p.name,
                    "frequency": p.frequency
                }
                for p in analysis.patterns
            ],
            "statistics": analysis.statistics
        }
        with open(args.output, 'w') as f:
            json.dump(output_dict, f, indent=2)
        print(f"\nDetailed analysis written to: {args.output}")


def cmd_analyze_code(args):
    """Analyze code structure."""
    from src.common.code_analyzer import CodeAnalyzer
    import json

    print(f"Analyzing code structure: {args.path}")

    path = Path(args.path)

    if path.is_file():
        structure = CodeAnalyzer.analyze_file(str(path))
        structures = [structure] if structure else []
    else:
        structures = CodeAnalyzer.analyze_directory(str(path))

    print(f"\nAnalyzed {len(structures)} files")
    print(f"Total Classes: {sum(len(s.classes) for s in structures)}")
    print(f"Total Functions: {sum(len(s.functions) for s in structures)}")
    print(f"Total Imports: {sum(len(s.imports) for s in structures)}")

    if args.output:
        chunks = []
        for struct in structures:
            chunks.extend(CodeAnalyzer.to_searchable_chunks(struct))

        with open(args.output, 'w') as f:
            json.dump(chunks, f, indent=2)
        print(f"\nAnalysis written to: {args.output}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="RAG-Powered Development Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Index your repository
  python rag_dev.py index ./my-project

  # Generate a feature
  python rag_dev.py feature "Add pagination to user list API"

  # Generate feature and create PR
  python rag_dev.py feature "Add email validation" --auto-pr

  # Analyze test patterns
  python rag_dev.py analyze-tests ./my-project

For more information, see README.md
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Index command
    index_parser = subparsers.add_parser(
        "index",
        help="Index a repository for RAG"
    )
    index_parser.add_argument(
        "repo_path",
        help="Path to repository root"
    )
    index_parser.add_argument(
        "--exts",
        nargs="*",
        default=[".md", ".py", ".ts", ".tsx", ".go", ".js"],
        help="File extensions to index (default: .md .py .ts .tsx .go .js)"
    )
    index_parser.add_argument(
        "--no-embeddings",
        action="store_true",
        help="Skip embedding generation (faster, but less accurate search)"
    )
    index_parser.add_argument(
        "--batch",
        type=int,
        default=64,
        help="Embedding batch size (default: 64)"
    )
    index_parser.add_argument(
        "--output",
        help="Output directory for index (default: ./local_index)"
    )

    # Feature command
    feature_parser = subparsers.add_parser(
        "feature",
        help="Generate a feature with tests from a description"
    )
    feature_parser.add_argument(
        "description",
        help="Feature description (e.g., 'Add user authentication with JWT')"
    )
    feature_parser.add_argument(
        "--auto-pr",
        action="store_true",
        help="Automatically create a PR after implementation"
    )
    feature_parser.add_argument(
        "--quiet",
        action="store_true",
        help="Minimal output mode"
    )

    # Analyze tests command
    analyze_tests_parser = subparsers.add_parser(
        "analyze-tests",
        help="Analyze test patterns in a repository"
    )
    analyze_tests_parser.add_argument(
        "repo_path",
        help="Path to repository root"
    )
    analyze_tests_parser.add_argument(
        "--output",
        help="Output file for detailed analysis (JSON)"
    )

    # Analyze code command
    analyze_code_parser = subparsers.add_parser(
        "analyze-code",
        help="Analyze code structure"
    )
    analyze_code_parser.add_argument(
        "path",
        help="File or directory to analyze"
    )
    analyze_code_parser.add_argument(
        "--output",
        help="Output file for analysis (JSON)"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Dispatch to command handlers
    commands = {
        "index": cmd_index,
        "feature": cmd_feature,
        "analyze-tests": cmd_analyze_tests,
        "analyze-code": cmd_analyze_code
    }

    handler = commands.get(args.command)
    if handler:
        try:
            handler(args)
        except KeyboardInterrupt:
            print("\n\nInterrupted by user")
            sys.exit(1)
        except Exception as e:
            print(f"\nERROR: {e}")
            if os.getenv("DEBUG"):
                raise
            sys.exit(1)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
