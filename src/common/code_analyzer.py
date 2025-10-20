"""
Code Structure Analyzer - Extract semantic information from code

Analyzes code to understand structure, patterns, and conventions.
This enhances RAG by indexing semantic information beyond raw text.
"""

import os
import re
import ast
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict


@dataclass
class FunctionInfo:
    """Information about a function or method."""
    name: str
    file_path: str
    line_number: int
    docstring: Optional[str]
    parameters: List[str]
    is_async: bool
    is_method: bool
    decorators: List[str]


@dataclass
class ClassInfo:
    """Information about a class."""
    name: str
    file_path: str
    line_number: int
    docstring: Optional[str]
    bases: List[str]
    methods: List[str]
    decorators: List[str]


@dataclass
class ImportInfo:
    """Information about imports."""
    module: str
    names: List[str]
    file_path: str
    line_number: int


@dataclass
class CodeStructure:
    """Complete code structure analysis."""
    file_path: str
    functions: List[FunctionInfo]
    classes: List[ClassInfo]
    imports: List[ImportInfo]
    global_variables: List[str]
    language: str


class PythonAnalyzer:
    """Analyzes Python code structure using AST."""

    @staticmethod
    def analyze_file(file_path: str) -> Optional[CodeStructure]:
        """
        Analyze a Python file.

        Args:
            file_path: Path to the Python file

        Returns:
            CodeStructure or None if analysis fails
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            tree = ast.parse(code)
        except Exception:
            return None

        functions: List[FunctionInfo] = []
        classes: List[ClassInfo] = []
        imports: List[ImportInfo] = []
        global_vars: List[str] = []

        for node in ast.walk(tree):
            # Analyze functions
            if isinstance(node, ast.FunctionDef):
                func_info = FunctionInfo(
                    name=node.name,
                    file_path=file_path,
                    line_number=node.lineno,
                    docstring=ast.get_docstring(node),
                    parameters=[arg.arg for arg in node.args.args],
                    is_async=isinstance(node, ast.AsyncFunctionDef),
                    is_method=PythonAnalyzer._is_method(node),
                    decorators=[PythonAnalyzer._get_decorator_name(d) for d in node.decorator_list]
                )
                functions.append(func_info)

            # Analyze classes
            elif isinstance(node, ast.ClassDef):
                methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
                class_info = ClassInfo(
                    name=node.name,
                    file_path=file_path,
                    line_number=node.lineno,
                    docstring=ast.get_docstring(node),
                    bases=[PythonAnalyzer._get_base_name(b) for b in node.bases],
                    methods=methods,
                    decorators=[PythonAnalyzer._get_decorator_name(d) for d in node.decorator_list]
                )
                classes.append(class_info)

            # Analyze imports
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(ImportInfo(
                        module=alias.name,
                        names=[alias.name],
                        file_path=file_path,
                        line_number=node.lineno
                    ))
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(ImportInfo(
                        module=node.module,
                        names=[alias.name for alias in node.names],
                        file_path=file_path,
                        line_number=node.lineno
                    ))

            # Analyze global variables
            elif isinstance(node, ast.Assign):
                if PythonAnalyzer._is_global_assign(node):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            global_vars.append(target.id)

        return CodeStructure(
            file_path=file_path,
            functions=functions,
            classes=classes,
            imports=imports,
            global_variables=global_vars,
            language="python"
        )

    @staticmethod
    def _is_method(node: ast.FunctionDef) -> bool:
        """Check if function is a method (inside a class)."""
        # This is a simplified check - would need parent tracking for accuracy
        return len(node.args.args) > 0 and node.args.args[0].arg in ('self', 'cls')

    @staticmethod
    def _get_decorator_name(node: ast.expr) -> str:
        """Extract decorator name."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return node.func.id
        return "unknown"

    @staticmethod
    def _get_base_name(node: ast.expr) -> str:
        """Extract base class name."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return node.attr
        return "unknown"

    @staticmethod
    def _is_global_assign(node: ast.Assign) -> bool:
        """Check if assignment is at module level."""
        # Simplified - would need scope tracking
        return True


class TypeScriptAnalyzer:
    """Analyzes TypeScript/JavaScript code structure."""

    @staticmethod
    def analyze_file(file_path: str) -> Optional[CodeStructure]:
        """
        Analyze a TypeScript/JavaScript file using regex patterns.

        Args:
            file_path: Path to the file

        Returns:
            CodeStructure or None if analysis fails
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
        except Exception:
            return None

        functions: List[FunctionInfo] = []
        classes: List[ClassInfo] = []
        imports: List[ImportInfo] = []

        # Find functions (simplified regex)
        func_pattern = r'(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)'
        for match in re.finditer(func_pattern, code):
            line_num = code[:match.start()].count('\n') + 1
            params = [p.strip().split(':')[0].strip() for p in match.group(2).split(',') if p.strip()]
            functions.append(FunctionInfo(
                name=match.group(1),
                file_path=file_path,
                line_number=line_num,
                docstring=None,
                parameters=params,
                is_async='async' in match.group(0),
                is_method=False,
                decorators=[]
            ))

        # Find arrow functions assigned to variables
        arrow_pattern = r'(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\(([^)]*)\)\s*=>'
        for match in re.finditer(arrow_pattern, code):
            line_num = code[:match.start()].count('\n') + 1
            params = [p.strip().split(':')[0].strip() for p in match.group(2).split(',') if p.strip()]
            functions.append(FunctionInfo(
                name=match.group(1),
                file_path=file_path,
                line_number=line_num,
                docstring=None,
                parameters=params,
                is_async='async' in match.group(0),
                is_method=False,
                decorators=[]
            ))

        # Find classes
        class_pattern = r'(?:export\s+)?class\s+(\w+)(?:\s+extends\s+(\w+))?'
        for match in re.finditer(class_pattern, code):
            line_num = code[:match.start()].count('\n') + 1
            bases = [match.group(2)] if match.group(2) else []
            classes.append(ClassInfo(
                name=match.group(1),
                file_path=file_path,
                line_number=line_num,
                docstring=None,
                bases=bases,
                methods=[],
                decorators=[]
            ))

        # Find imports
        import_pattern = r'import\s+(?:{([^}]+)}|(\w+))\s+from\s+[\'"]([^\'"]+)[\'"]'
        for match in re.finditer(import_pattern, code):
            line_num = code[:match.start()].count('\n') + 1
            if match.group(1):  # Named imports
                names = [n.strip().split(' as ')[0].strip() for n in match.group(1).split(',')]
            else:  # Default import
                names = [match.group(2)]
            imports.append(ImportInfo(
                module=match.group(3),
                names=names,
                file_path=file_path,
                line_number=line_num
            ))

        return CodeStructure(
            file_path=file_path,
            functions=functions,
            classes=classes,
            imports=imports,
            global_variables=[],
            language="typescript"
        )


class CodeAnalyzer:
    """Main code analyzer that dispatches to language-specific analyzers."""

    ANALYZERS = {
        '.py': PythonAnalyzer,
        '.ts': TypeScriptAnalyzer,
        '.tsx': TypeScriptAnalyzer,
        '.js': TypeScriptAnalyzer,
        '.jsx': TypeScriptAnalyzer,
    }

    @staticmethod
    def analyze_file(file_path: str) -> Optional[CodeStructure]:
        """
        Analyze a code file.

        Args:
            file_path: Path to the file

        Returns:
            CodeStructure or None if not supported/failed
        """
        ext = Path(file_path).suffix
        analyzer = CodeAnalyzer.ANALYZERS.get(ext)

        if analyzer:
            return analyzer.analyze_file(file_path)
        return None

    @staticmethod
    def analyze_directory(
        directory: str,
        extensions: Optional[List[str]] = None
    ) -> List[CodeStructure]:
        """
        Analyze all code files in a directory.

        Args:
            directory: Root directory to analyze
            extensions: File extensions to analyze (default: all supported)

        Returns:
            List of CodeStructure objects
        """
        if extensions is None:
            extensions = list(CodeAnalyzer.ANALYZERS.keys())

        results: List[CodeStructure] = []
        root = Path(directory)

        for ext in extensions:
            for file_path in root.rglob(f"*{ext}"):
                if file_path.is_file():
                    structure = CodeAnalyzer.analyze_file(str(file_path))
                    if structure:
                        results.append(structure)

        return results

    @staticmethod
    def to_searchable_chunks(structure: CodeStructure) -> List[Dict[str, Any]]:
        """
        Convert code structure to searchable chunks for RAG.

        Args:
            structure: CodeStructure to convert

        Returns:
            List of searchable document chunks
        """
        chunks: List[Dict[str, Any]] = []

        # File overview chunk
        chunks.append({
            "id": f"{structure.file_path}#overview",
            "path": structure.file_path,
            "type": "overview",
            "content": f"""
File: {structure.file_path}
Language: {structure.language}
Classes: {len(structure.classes)}
Functions: {len(structure.functions)}
Imports: {len(structure.imports)}

Classes: {', '.join(c.name for c in structure.classes)}
Functions: {', '.join(f.name for f in structure.functions)}
Key Imports: {', '.join(i.module for i in structure.imports[:10])}
            """.strip()
        })

        # Class chunks
        for cls in structure.classes:
            chunks.append({
                "id": f"{structure.file_path}#{cls.name}",
                "path": structure.file_path,
                "type": "class",
                "name": cls.name,
                "line": cls.line_number,
                "content": f"""
Class: {cls.name}
File: {structure.file_path}:{cls.line_number}
Bases: {', '.join(cls.bases) if cls.bases else 'None'}
Methods: {', '.join(cls.methods)}
Decorators: {', '.join(cls.decorators) if cls.decorators else 'None'}
Documentation: {cls.docstring if cls.docstring else 'Not documented'}
            """.strip()
            })

        # Function chunks
        for func in structure.functions:
            chunks.append({
                "id": f"{structure.file_path}#{func.name}",
                "path": structure.file_path,
                "type": "function",
                "name": func.name,
                "line": func.line_number,
                "content": f"""
{'Method' if func.is_method else 'Function'}: {func.name}
File: {structure.file_path}:{func.line_number}
Parameters: {', '.join(func.parameters) if func.parameters else 'None'}
Async: {func.is_async}
Decorators: {', '.join(func.decorators) if func.decorators else 'None'}
Documentation: {func.docstring if func.docstring else 'Not documented'}
            """.strip()
            })

        return chunks


def main():
    """CLI for code analysis."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Analyze code structure")
    parser.add_argument("path", help="File or directory to analyze")
    parser.add_argument("--output", help="Output file for analysis results")
    parser.add_argument("--format", choices=["json", "chunks"], default="json",
                       help="Output format")

    args = parser.parse_args()
    path = Path(args.path)

    if path.is_file():
        structure = CodeAnalyzer.analyze_file(str(path))
        structures = [structure] if structure else []
    else:
        structures = CodeAnalyzer.analyze_directory(str(path))

    if args.format == "chunks":
        all_chunks = []
        for struct in structures:
            all_chunks.extend(CodeAnalyzer.to_searchable_chunks(struct))
        output = all_chunks
    else:
        output = [asdict(s) for s in structures]

    if args.output:
        with open(args.output, 'w') as f:
            json.dump(output, f, indent=2)
        print(f"Analysis written to {args.output}")
    else:
        print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
