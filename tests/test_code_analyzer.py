"""
Tests for code structure analyzer
"""

import os
import tempfile
from pathlib import Path
import pytest

from src.common.code_analyzer import (
    PythonAnalyzer,
    TypeScriptAnalyzer,
    CodeAnalyzer,
    FunctionInfo,
    ClassInfo
)


class TestPythonAnalyzer:
    """Test Python code analysis."""

    def test_analyze_simple_function(self, tmp_path):
        """Test analyzing a simple Python function."""
        code = '''
def hello_world(name: str) -> str:
    """Say hello to someone."""
    return f"Hello, {name}!"
'''
        test_file = tmp_path / "test.py"
        test_file.write_text(code)

        structure = PythonAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert structure.language == "python"
        assert len(structure.functions) == 1

        func = structure.functions[0]
        assert func.name == "hello_world"
        assert "name" in func.parameters
        assert func.docstring == "Say hello to someone."
        assert not func.is_async

    def test_analyze_class(self, tmp_path):
        """Test analyzing a Python class."""
        code = '''
class UserManager:
    """Manages user operations."""

    def __init__(self, db):
        self.db = db

    def create_user(self, name: str):
        """Create a new user."""
        pass

    async def fetch_user(self, user_id: int):
        """Fetch user by ID."""
        pass
'''
        test_file = tmp_path / "test.py"
        test_file.write_text(code)

        structure = PythonAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert len(structure.classes) == 1

        cls = structure.classes[0]
        assert cls.name == "UserManager"
        assert cls.docstring == "Manages user operations."
        assert "__init__" in cls.methods
        assert "create_user" in cls.methods
        assert "fetch_user" in cls.methods

        # Check functions (includes methods)
        assert len(structure.functions) >= 3

    def test_analyze_imports(self, tmp_path):
        """Test analyzing Python imports."""
        code = '''
import os
import sys
from pathlib import Path
from typing import List, Dict
'''
        test_file = tmp_path / "test.py"
        test_file.write_text(code)

        structure = PythonAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert len(structure.imports) >= 4

        # Check specific imports
        import_modules = [imp.module for imp in structure.imports]
        assert "os" in import_modules
        assert "sys" in import_modules
        assert "pathlib" in import_modules

    def test_analyze_decorators(self, tmp_path):
        """Test analyzing decorators."""
        code = '''
import pytest

@pytest.fixture
def sample_data():
    return {"key": "value"}

@pytest.mark.parametrize("input,expected", [(1, 2), (2, 3)])
def test_increment(input, expected):
    assert input + 1 == expected
'''
        test_file = tmp_path / "test.py"
        test_file.write_text(code)

        structure = PythonAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert len(structure.functions) == 2

        # Check decorators
        decorators = [dec for func in structure.functions for dec in func.decorators]
        assert "pytest" in str(decorators)


class TestTypeScriptAnalyzer:
    """Test TypeScript/JavaScript code analysis."""

    def test_analyze_function(self, tmp_path):
        """Test analyzing TypeScript function."""
        code = '''
export function greet(name: string): string {
    return `Hello, ${name}!`;
}

async function fetchData(url: string) {
    const response = await fetch(url);
    return response.json();
}
'''
        test_file = tmp_path / "test.ts"
        test_file.write_text(code)

        structure = TypeScriptAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert structure.language == "typescript"
        assert len(structure.functions) == 2

        func_names = [f.name for f in structure.functions]
        assert "greet" in func_names
        assert "fetchData" in func_names

        # Check async detection
        async_funcs = [f for f in structure.functions if f.is_async]
        assert len(async_funcs) == 1
        assert async_funcs[0].name == "fetchData"

    def test_analyze_arrow_functions(self, tmp_path):
        """Test analyzing arrow functions."""
        code = '''
export const add = (a: number, b: number) => a + b;

const multiply = async (x: number, y: number) => {
    return x * y;
};
'''
        test_file = tmp_path / "test.ts"
        test_file.write_text(code)

        structure = TypeScriptAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert len(structure.functions) == 2

        func_names = [f.name for f in structure.functions]
        assert "add" in func_names
        assert "multiply" in func_names

    def test_analyze_class(self, tmp_path):
        """Test analyzing TypeScript class."""
        code = '''
export class DataService extends BaseService {
    async getData() {
        return this.fetch('/data');
    }

    setData(data: any) {
        this.data = data;
    }
}
'''
        test_file = tmp_path / "test.ts"
        test_file.write_text(code)

        structure = TypeScriptAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert len(structure.classes) == 1

        cls = structure.classes[0]
        assert cls.name == "DataService"
        assert "BaseService" in cls.bases

    def test_analyze_imports(self, tmp_path):
        """Test analyzing TypeScript imports."""
        code = '''
import React from 'react';
import { useState, useEffect } from 'react';
import type { User } from './types';
import * as utils from './utils';
'''
        test_file = tmp_path / "test.ts"
        test_file.write_text(code)

        structure = TypeScriptAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert len(structure.imports) >= 3

        modules = [imp.module for imp in structure.imports]
        assert "react" in modules


class TestCodeAnalyzer:
    """Test main CodeAnalyzer dispatcher."""

    def test_analyze_python_file(self, tmp_path):
        """Test analyzing Python file."""
        code = "def test(): pass"
        test_file = tmp_path / "test.py"
        test_file.write_text(code)

        structure = CodeAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert structure.language == "python"

    def test_analyze_typescript_file(self, tmp_path):
        """Test analyzing TypeScript file."""
        code = "function test() {}"
        test_file = tmp_path / "test.ts"
        test_file.write_text(code)

        structure = CodeAnalyzer.analyze_file(str(test_file))

        assert structure is not None
        assert structure.language == "typescript"

    def test_analyze_directory(self, tmp_path):
        """Test analyzing entire directory."""
        # Create test files
        (tmp_path / "file1.py").write_text("def func1(): pass")
        (tmp_path / "file2.py").write_text("def func2(): pass")
        (tmp_path / "file3.ts").write_text("function func3() {}")

        structures = CodeAnalyzer.analyze_directory(str(tmp_path))

        assert len(structures) == 3
        languages = {s.language for s in structures}
        assert "python" in languages
        assert "typescript" in languages

    def test_to_searchable_chunks(self, tmp_path):
        """Test converting structure to searchable chunks."""
        code = '''
class Calculator:
    """Simple calculator."""

    def add(self, a: int, b: int) -> int:
        """Add two numbers."""
        return a + b
'''
        test_file = tmp_path / "calc.py"
        test_file.write_text(code)

        structure = CodeAnalyzer.analyze_file(str(test_file))
        chunks = CodeAnalyzer.to_searchable_chunks(structure)

        assert len(chunks) > 0

        # Should have overview, class, and function chunks
        chunk_types = [c["type"] for c in chunks]
        assert "overview" in chunk_types
        assert "class" in chunk_types
        assert "function" in chunk_types

        # Check content is present
        for chunk in chunks:
            assert "content" in chunk
            assert len(chunk["content"]) > 0


@pytest.fixture
def tmp_path(tmp_path_factory):
    """Create temporary directory for tests."""
    return tmp_path_factory.mktemp("test_code_analyzer")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
