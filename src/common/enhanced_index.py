"""
Enhanced Repository Indexing - Creates rich RAG indices with code structure

Combines:
- Raw code text chunks
- Code structure metadata (classes, functions)
- Test patterns
- Semantic relationships
"""

import os
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any, Optional

try:
    from openai import OpenAI  # type: ignore
except Exception:
    OpenAI = None

from .code_analyzer import CodeAnalyzer, CodeStructure
from .test_analyzer import TestPatternDetector, TestAnalysis
from .local_index import chunk_text, embed_texts

LOCAL_INDEX_DIR = os.getenv("LOCAL_INDEX_DIR", "local_index")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


def iter_files(root: Path, exts: List[str]) -> List[Path]:
    """Recursively find files with given extensions."""
    results: List[Path] = []
    for p in root.rglob("*"):
        if p.is_file() and (not exts or any(p.name.endswith(e) for e in exts)):
            results.append(p)
    return results


def read_text(path: Path) -> str:
    """Read text file with error handling."""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def create_enhanced_index(
    repo_path: str,
    extensions: Optional[List[str]] = None,
    include_embeddings: bool = True,
    batch_size: int = 64
) -> Dict[str, Any]:
    """
    Create an enhanced index with code structure analysis.

    Args:
        repo_path: Path to repository
        extensions: File extensions to index
        include_embeddings: Whether to generate embeddings
        batch_size: Batch size for embeddings

    Returns:
        Dictionary with index statistics
    """
    if extensions is None:
        extensions = [".md", ".py", ".ts", ".tsx", ".js", ".jsx", ".go"]

    root = Path(repo_path)
    out_dir = Path(LOCAL_INDEX_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Output files
    corpus_path = out_dir / "corpus.jsonl"
    structure_path = out_dir / "code_structure.jsonl"
    test_analysis_path = out_dir / "test_analysis.json"

    print(f"Indexing repository: {repo_path}")
    print(f"Extensions: {', '.join(extensions)}")

    # Step 1: Find all files
    files = iter_files(root, extensions)
    print(f"Found {len(files)} files")

    # Step 2: Create text chunks (standard RAG)
    print("\nCreating text chunks...")
    text_docs: List[Dict[str, Any]] = []
    for i, file_path in enumerate(files):
        if i % 50 == 0:
            print(f"  Processing {i}/{len(files)}...")

        text = read_text(file_path)
        if not text:
            continue

        chunks = chunk_text(text, max_chars=2000, overlap=200)
        for chunk_idx, chunk in enumerate(chunks):
            text_docs.append({
                "id": f"{file_path.as_posix()}#chunk{chunk_idx}",
                "path": file_path.as_posix(),
                "type": "text_chunk",
                "content": chunk,
                "metadata": {
                    "chunk_index": chunk_idx,
                    "total_chunks": len(chunks)
                }
            })

    print(f"Created {len(text_docs)} text chunks")

    # Step 3: Analyze code structure
    print("\nAnalyzing code structure...")
    code_structures: List[CodeStructure] = []
    structure_docs: List[Dict[str, Any]] = []

    code_files = [f for f in files if f.suffix in ['.py', '.ts', '.tsx', '.js', '.jsx']]
    for i, file_path in enumerate(code_files):
        if i % 50 == 0:
            print(f"  Analyzing {i}/{len(code_files)}...")

        structure = CodeAnalyzer.analyze_file(str(file_path))
        if structure:
            code_structures.append(structure)

            # Convert to searchable chunks
            chunks = CodeAnalyzer.to_searchable_chunks(structure)
            structure_docs.extend(chunks)

    print(f"Analyzed {len(code_structures)} code files")
    print(f"Created {len(structure_docs)} structure chunks")

    # Step 4: Analyze test patterns
    print("\nAnalyzing test patterns...")
    test_analysis = TestPatternDetector.analyze_directory(repo_path)
    print(f"Found {test_analysis.statistics['total_test_files']} test files")
    print(f"Primary framework: {test_analysis.framework.name}")

    # Step 5: Combine all documents
    all_docs = text_docs + structure_docs
    print(f"\nTotal documents: {len(all_docs)}")

    # Step 6: Generate embeddings (optional)
    if include_embeddings and OPENAI_API_KEY and OpenAI:
        print("\nGenerating embeddings...")
        for i in range(0, len(all_docs), batch_size):
            if i % (batch_size * 5) == 0:
                print(f"  Embedding {i}/{len(all_docs)}...")

            batch = all_docs[i : i + batch_size]
            texts = [doc["content"] for doc in batch]
            vectors = embed_texts(texts)

            for doc, vector in zip(batch, vectors):
                doc["vector"] = vector
        print("Embeddings complete")
    else:
        print("\nSkipping embeddings (no API key or disabled)")

    # Step 7: Write outputs
    print("\nWriting index files...")

    # Write main corpus
    with corpus_path.open("w", encoding="utf-8") as f:
        for doc in all_docs:
            f.write(json.dumps(doc) + "\n")
    print(f"  Wrote {corpus_path}")

    # Write code structure metadata
    with structure_path.open("w", encoding="utf-8") as f:
        for struct in code_structures:
            # Convert to dict
            struct_dict = {
                "file_path": struct.file_path,
                "language": struct.language,
                "functions": [
                    {
                        "name": f.name,
                        "line": f.line_number,
                        "params": f.parameters,
                        "is_async": f.is_async,
                        "is_method": f.is_method
                    }
                    for f in struct.functions
                ],
                "classes": [
                    {
                        "name": c.name,
                        "line": c.line_number,
                        "bases": c.bases,
                        "methods": c.methods
                    }
                    for c in struct.classes
                ]
            }
            f.write(json.dumps(struct_dict) + "\n")
    print(f"  Wrote {structure_path}")

    # Write test analysis
    with test_analysis_path.open("w", encoding="utf-8") as f:
        # Convert to dict manually to handle nested dataclasses
        analysis_dict = {
            "framework": {
                "name": test_analysis.framework.name,
                "confidence": test_analysis.framework.confidence,
                "indicators": test_analysis.framework.indicators
            },
            "conventions": {
                "file_patterns": test_analysis.conventions.file_patterns,
                "naming_patterns": test_analysis.conventions.naming_patterns,
                "directory_structure": test_analysis.conventions.directory_structure
            },
            "patterns": [
                {
                    "type": p.pattern_type,
                    "name": p.name,
                    "example": p.example,
                    "frequency": p.frequency
                }
                for p in test_analysis.patterns
            ],
            "sample_tests": test_analysis.sample_tests,
            "statistics": test_analysis.statistics
        }
        json.dump(analysis_dict, f, indent=2)
    print(f"  Wrote {test_analysis_path}")

    # Return statistics
    stats = {
        "repository": repo_path,
        "total_files": len(files),
        "code_files": len(code_files),
        "text_chunks": len(text_docs),
        "structure_chunks": len(structure_docs),
        "total_documents": len(all_docs),
        "test_files": test_analysis.statistics['total_test_files'],
        "test_framework": test_analysis.framework.name,
        "has_embeddings": include_embeddings and OPENAI_API_KEY is not None,
        "output_dir": str(out_dir)
    }

    print("\n" + "="*60)
    print("INDEXING COMPLETE")
    print("="*60)
    for key, value in stats.items():
        print(f"  {key}: {value}")
    print("="*60)

    return stats


def main():
    """CLI for enhanced indexing."""
    parser = argparse.ArgumentParser(
        description="Create enhanced RAG index with code structure analysis"
    )
    parser.add_argument(
        "path",
        type=str,
        help="Path to repository root"
    )
    parser.add_argument(
        "--exts",
        nargs="*",
        default=[".md", ".py", ".ts", ".tsx", ".go", ".js"],
        help="File extensions to index"
    )
    parser.add_argument(
        "--no-embeddings",
        action="store_true",
        help="Skip embedding generation"
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=64,
        help="Embedding batch size"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        help="Output directory (default: LOCAL_INDEX_DIR env or './local_index')"
    )

    args = parser.parse_args()

    # Override output directory if specified
    if args.output_dir:
        global LOCAL_INDEX_DIR
        LOCAL_INDEX_DIR = args.output_dir

    create_enhanced_index(
        repo_path=args.path,
        extensions=args.exts,
        include_embeddings=not args.no_embeddings,
        batch_size=args.batch
    )


if __name__ == "__main__":
    main()
