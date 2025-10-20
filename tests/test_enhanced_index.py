"""
Tests for enhanced indexing
"""

import json
import pytest
from pathlib import Path

from src.common.enhanced_index import (
    create_enhanced_index,
    iter_files,
    read_text
)


class TestEnhancedIndex:
    """Test enhanced indexing functionality."""

    def test_iter_files(self, tmp_path):
        """Test file iteration."""
        # Create test files
        (tmp_path / "file1.py").write_text("print('hello')")
        (tmp_path / "file2.ts").write_text("console.log('hello');")
        (tmp_path / "file3.md").write_text("# Hello")
        (tmp_path / "file4.txt").write_text("not included")

        files = iter_files(tmp_path, [".py", ".ts", ".md"])

        assert len(files) == 3
        extensions = {f.suffix for f in files}
        assert ".py" in extensions
        assert ".ts" in extensions
        assert ".md" in extensions
        assert ".txt" not in extensions

    def test_read_text(self, tmp_path):
        """Test text reading with encoding handling."""
        test_file = tmp_path / "test.py"
        content = "def hello(): pass"
        test_file.write_text(content)

        result = read_text(test_file)

        assert result == content

    def test_create_enhanced_index_basic(self, tmp_path):
        """Test basic index creation."""
        # Create a simple repository structure
        src_dir = tmp_path / "src"
        src_dir.mkdir()

        (src_dir / "main.py").write_text('''
def main():
    """Main function."""
    print("Hello, World!")

if __name__ == "__main__":
    main()
''')

        (src_dir / "utils.py").write_text('''
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b
''')

        # Create tests
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()

        (tests_dir / "test_utils.py").write_text('''
import pytest
from src.utils import add

def test_add():
    assert add(1, 2) == 3
''')

        # Create index
        import os
        output_dir = tmp_path / "index"
        os.environ["LOCAL_INDEX_DIR"] = str(output_dir)

        stats = create_enhanced_index(
            repo_path=str(tmp_path),
            extensions=[".py"],
            include_embeddings=False,  # Skip embeddings for speed
            batch_size=10
        )

        # Verify outputs exist
        assert (output_dir / "corpus.jsonl").exists()
        assert (output_dir / "code_structure.jsonl").exists()
        assert (output_dir / "test_analysis.json").exists()

        # Verify statistics
        assert stats["total_files"] >= 3
        assert stats["code_files"] >= 3
        assert stats["total_documents"] > 0
        assert stats["test_framework"] in ["pytest", "unknown"]

    def test_index_with_code_structure(self, tmp_path):
        """Test that code structure is properly indexed."""
        # Create Python file
        (tmp_path / "example.py").write_text('''
class Calculator:
    """A simple calculator."""

    def add(self, a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    def subtract(self, a: int, b: int) -> int:
        """Subtract two numbers."""
        return a - b
''')

        # Create index
        import os
        output_dir = tmp_path / "index"
        os.environ["LOCAL_INDEX_DIR"] = str(output_dir)

        create_enhanced_index(
            repo_path=str(tmp_path),
            extensions=[".py"],
            include_embeddings=False,
            batch_size=10
        )

        # Read code structure
        structure_file = output_dir / "code_structure.jsonl"
        assert structure_file.exists()

        structures = []
        with structure_file.open("r") as f:
            for line in f:
                structures.append(json.loads(line))

        # Should have one structure for example.py
        assert len(structures) >= 1

        # Find the Calculator class
        calc_structure = None
        for struct in structures:
            if any(cls["name"] == "Calculator" for cls in struct.get("classes", [])):
                calc_structure = struct
                break

        assert calc_structure is not None

        # Verify class info
        calc_class = [c for c in calc_structure["classes"] if c["name"] == "Calculator"][0]
        assert "add" in calc_class["methods"]
        assert "subtract" in calc_class["methods"]

    def test_index_with_test_analysis(self, tmp_path):
        """Test that test patterns are properly analyzed."""
        # Create test directory
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()

        (tests_dir / "test_math.py").write_text('''
import pytest

@pytest.fixture
def calculator():
    return Calculator()

def test_addition(calculator):
    assert calculator.add(1, 2) == 3

def test_subtraction(calculator):
    assert calculator.subtract(5, 3) == 2
''')

        # Create index
        import os
        output_dir = tmp_path / "index"
        os.environ["LOCAL_INDEX_DIR"] = str(output_dir)

        create_enhanced_index(
            repo_path=str(tmp_path),
            extensions=[".py"],
            include_embeddings=False,
            batch_size=10
        )

        # Read test analysis
        analysis_file = output_dir / "test_analysis.json"
        assert analysis_file.exists()

        with analysis_file.open("r") as f:
            analysis = json.load(f)

        # Verify framework detection
        assert analysis["framework"]["name"] in ["pytest", "unknown"]
        assert analysis["statistics"]["total_test_files"] >= 1

        # Verify patterns found
        assert len(analysis["patterns"]) > 0

    def test_corpus_content(self, tmp_path):
        """Test that corpus contains expected content."""
        # Create a simple file
        (tmp_path / "readme.md").write_text("# Test Project\n\nThis is a test.")

        # Create index
        import os
        output_dir = tmp_path / "index"
        os.environ["LOCAL_INDEX_DIR"] = str(output_dir)

        create_enhanced_index(
            repo_path=str(tmp_path),
            extensions=[".md"],
            include_embeddings=False,
            batch_size=10
        )

        # Read corpus
        corpus_file = output_dir / "corpus.jsonl"
        assert corpus_file.exists()

        documents = []
        with corpus_file.open("r") as f:
            for line in f:
                documents.append(json.loads(line))

        # Should have at least one document
        assert len(documents) > 0

        # Check document structure
        doc = documents[0]
        assert "id" in doc
        assert "path" in doc
        assert "content" in doc
        assert "type" in doc


@pytest.fixture
def tmp_path(tmp_path_factory):
    """Create temporary directory for tests."""
    return tmp_path_factory.mktemp("test_enhanced_index")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
