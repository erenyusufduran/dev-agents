"""
Test Pattern Analyzer - Detect and understand test patterns in a codebase

Analyzes existing tests to understand:
- Test framework and conventions
- Common patterns and practices
- Fixture and mock usage
- Assertion styles
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, asdict
from collections import Counter

from .code_analyzer import CodeAnalyzer, CodeStructure, FunctionInfo


@dataclass
class TestPattern:
    """Represents a detected test pattern."""
    pattern_type: str  # framework, fixture, mock, assertion, setup
    name: str
    example: str
    frequency: int
    file_examples: List[str]


@dataclass
class TestFrameworkInfo:
    """Information about the test framework being used."""
    name: str  # pytest, unittest, jest, mocha, etc.
    confidence: float  # 0-1
    indicators: List[str]  # What indicated this framework


@dataclass
class TestConventions:
    """Test conventions found in the codebase."""
    file_patterns: List[str]  # test_*.py, *.test.ts, etc.
    naming_patterns: List[str]  # test_*, should_*, it_*, etc.
    directory_structure: str  # tests/, __tests__, inline, etc.


@dataclass
class TestAnalysis:
    """Complete test analysis for a codebase."""
    framework: TestFrameworkInfo
    conventions: TestConventions
    patterns: List[TestPattern]
    sample_tests: List[Dict[str, Any]]
    statistics: Dict[str, Any]


class TestPatternDetector:
    """Detects test patterns in a codebase."""

    # Test file patterns by language
    TEST_FILE_PATTERNS = {
        'python': [
            r'test_.*\.py$',
            r'.*_test\.py$',
            r'tests?\.py$'
        ],
        'typescript': [
            r'.*\.test\.(ts|tsx|js|jsx)$',
            r'.*\.spec\.(ts|tsx|js|jsx)$',
            r'__tests__/.*\.(ts|tsx|js|jsx)$'
        ]
    }

    # Framework indicators
    FRAMEWORK_INDICATORS = {
        'pytest': [
            r'import pytest',
            r'@pytest\.',
            r'pytest\.',
            r'def test_'
        ],
        'unittest': [
            r'import unittest',
            r'from unittest',
            r'class.*\(unittest\.TestCase\)',
            r'self\.assert'
        ],
        'jest': [
            r'describe\(',
            r'it\(',
            r'test\(',
            r'expect\(',
            r'jest\.'
        ],
        'mocha': [
            r'describe\(',
            r'it\(',
            r'chai',
            r'should\.'
        ]
    }

    @staticmethod
    def is_test_file(file_path: str) -> bool:
        """Check if a file is likely a test file."""
        path = Path(file_path)

        # Check if in test directory
        if any(part in ['test', 'tests', '__tests__', 'spec'] for part in path.parts):
            return True

        # Check file name patterns
        name = path.name
        for patterns in TestPatternDetector.TEST_FILE_PATTERNS.values():
            for pattern in patterns:
                if re.search(pattern, name):
                    return True

        return False

    @staticmethod
    def detect_framework(code: str, file_path: str) -> TestFrameworkInfo:
        """
        Detect the test framework used.

        Args:
            code: Source code
            file_path: Path to the file

        Returns:
            TestFrameworkInfo
        """
        scores: Dict[str, int] = {}

        for framework, indicators in TestPatternDetector.FRAMEWORK_INDICATORS.items():
            score = 0
            found_indicators = []
            for indicator in indicators:
                matches = len(re.findall(indicator, code))
                if matches > 0:
                    score += matches
                    found_indicators.append(indicator)

            if score > 0:
                scores[framework] = score

        if not scores:
            return TestFrameworkInfo(
                name="unknown",
                confidence=0.0,
                indicators=[]
            )

        # Get framework with highest score
        best_framework = max(scores.items(), key=lambda x: x[1])
        total_score = sum(scores.values())

        return TestFrameworkInfo(
            name=best_framework[0],
            confidence=best_framework[1] / total_score if total_score > 0 else 0.0,
            indicators=TestPatternDetector.FRAMEWORK_INDICATORS[best_framework[0]]
        )

    @staticmethod
    def find_test_functions(structure: CodeStructure) -> List[FunctionInfo]:
        """Find test functions in a code structure."""
        test_funcs = []

        for func in structure.functions:
            # Check if name suggests it's a test
            name_lower = func.name.lower()
            if (name_lower.startswith('test_') or
                name_lower.startswith('should_') or
                name_lower.startswith('it_') or
                'test' in name_lower):
                test_funcs.append(func)

            # Check decorators
            if any('test' in dec.lower() for dec in func.decorators):
                test_funcs.append(func)

        return test_funcs

    @staticmethod
    def detect_patterns(code: str) -> List[TestPattern]:
        """
        Detect common test patterns in code.

        Args:
            code: Source code to analyze

        Returns:
            List of detected patterns
        """
        patterns: List[TestPattern] = []

        # Fixture patterns (pytest)
        fixture_pattern = r'@pytest\.fixture(?:\([^)]*\))?'
        fixtures = re.findall(fixture_pattern, code)
        if fixtures:
            patterns.append(TestPattern(
                pattern_type="fixture",
                name="pytest.fixture",
                example=fixtures[0] if fixtures else "",
                frequency=len(fixtures),
                file_examples=[]
            ))

        # Mock patterns
        mock_patterns = [
            (r'unittest\.mock\.Mock', 'unittest.mock.Mock'),
            (r'@mock\.patch', 'mock.patch decorator'),
            (r'jest\.fn\(', 'jest.fn'),
            (r'jest\.mock\(', 'jest.mock')
        ]
        for pattern, name in mock_patterns:
            mocks = re.findall(pattern, code)
            if mocks:
                patterns.append(TestPattern(
                    pattern_type="mock",
                    name=name,
                    example=mocks[0] if mocks else "",
                    frequency=len(mocks),
                    file_examples=[]
                ))

        # Assertion patterns
        assertion_patterns = [
            (r'assert [^=\n]+', 'assert statement'),
            (r'self\.assert\w+', 'unittest assertions'),
            (r'expect\([^)]+\)\.to', 'expect assertion'),
            (r'\.should\.', 'should assertion')
        ]
        for pattern, name in assertion_patterns:
            assertions = re.findall(pattern, code)
            if assertions:
                patterns.append(TestPattern(
                    pattern_type="assertion",
                    name=name,
                    example=assertions[0][:100] if assertions else "",
                    frequency=len(assertions),
                    file_examples=[]
                ))

        # Setup/teardown patterns
        setup_patterns = [
            (r'def setUp\(', 'setUp method'),
            (r'def tearDown\(', 'tearDown method'),
            (r'@pytest\.fixture.*scope', 'pytest scoped fixture'),
            (r'beforeEach\(', 'beforeEach hook'),
            (r'afterEach\(', 'afterEach hook')
        ]
        for pattern, name in setup_patterns:
            setups = re.findall(pattern, code)
            if setups:
                patterns.append(TestPattern(
                    pattern_type="setup",
                    name=name,
                    example=setups[0] if setups else "",
                    frequency=len(setups),
                    file_examples=[]
                ))

        return patterns

    @staticmethod
    def analyze_test_conventions(test_files: List[str]) -> TestConventions:
        """
        Analyze test file organization and naming conventions.

        Args:
            test_files: List of test file paths

        Returns:
            TestConventions
        """
        file_patterns: Counter = Counter()
        naming_patterns: Counter = Counter()
        directories: Set[str] = set()

        for file_path in test_files:
            path = Path(file_path)

            # Track directory patterns
            for part in path.parts:
                if 'test' in part.lower():
                    directories.add(part)

            # Track file patterns
            name = path.name
            if name.startswith('test_'):
                file_patterns['test_*.ext'] += 1
                naming_patterns['test_*'] += 1
            elif name.endswith('_test.py'):
                file_patterns['*_test.py'] += 1
                naming_patterns['*_test'] += 1
            elif '.test.' in name:
                file_patterns['*.test.ext'] += 1
                naming_patterns['*.test.*'] += 1
            elif '.spec.' in name:
                file_patterns['*.spec.ext'] += 1
                naming_patterns['*.spec.*'] += 1

        # Determine directory structure
        if 'tests' in directories or 'test' in directories:
            dir_structure = 'separate tests/ directory'
        elif '__tests__' in directories:
            dir_structure = '__tests__/ directory (JS style)'
        else:
            dir_structure = 'inline with source code'

        return TestConventions(
            file_patterns=[k for k, v in file_patterns.most_common(3)],
            naming_patterns=[k for k, v in naming_patterns.most_common(3)],
            directory_structure=dir_structure
        )

    @staticmethod
    def analyze_directory(directory: str) -> TestAnalysis:
        """
        Analyze all tests in a directory.

        Args:
            directory: Root directory to analyze

        Returns:
            TestAnalysis with complete analysis
        """
        test_files: List[str] = []
        all_patterns: List[TestPattern] = []
        frameworks: Counter = Counter()
        sample_tests: List[Dict[str, Any]] = []

        # Find all test files
        root = Path(directory)
        for path in root.rglob("*"):
            if path.is_file() and TestPatternDetector.is_test_file(str(path)):
                test_files.append(str(path))

        # Analyze each test file
        for test_file in test_files[:50]:  # Limit to avoid excessive processing
            try:
                with open(test_file, 'r', encoding='utf-8') as f:
                    code = f.read()

                # Detect framework
                framework_info = TestPatternDetector.detect_framework(code, test_file)
                if framework_info.name != "unknown":
                    frameworks[framework_info.name] += 1

                # Detect patterns
                patterns = TestPatternDetector.detect_patterns(code)
                for pattern in patterns:
                    pattern.file_examples.append(test_file)
                all_patterns.extend(patterns)

                # Get sample test structure
                structure = CodeAnalyzer.analyze_file(test_file)
                if structure:
                    test_funcs = TestPatternDetector.find_test_functions(structure)
                    if test_funcs and len(sample_tests) < 5:
                        sample_tests.append({
                            'file': test_file,
                            'function': test_funcs[0].name,
                            'parameters': test_funcs[0].parameters,
                            'has_docstring': test_funcs[0].docstring is not None
                        })

            except Exception:
                continue

        # Determine primary framework
        if frameworks:
            primary_framework = frameworks.most_common(1)[0]
            framework = TestFrameworkInfo(
                name=primary_framework[0],
                confidence=primary_framework[1] / len(test_files) if test_files else 0.0,
                indicators=TestPatternDetector.FRAMEWORK_INDICATORS.get(primary_framework[0], [])
            )
        else:
            framework = TestFrameworkInfo(
                name="unknown",
                confidence=0.0,
                indicators=[]
            )

        # Analyze conventions
        conventions = TestPatternDetector.analyze_test_conventions(test_files)

        # Aggregate patterns
        pattern_counts: Dict[str, TestPattern] = {}
        for pattern in all_patterns:
            key = f"{pattern.pattern_type}:{pattern.name}"
            if key in pattern_counts:
                pattern_counts[key].frequency += pattern.frequency
                pattern_counts[key].file_examples.extend(pattern.file_examples[:2])
            else:
                pattern_counts[key] = pattern

        unique_patterns = sorted(
            pattern_counts.values(),
            key=lambda p: p.frequency,
            reverse=True
        )

        # Statistics
        statistics = {
            'total_test_files': len(test_files),
            'total_patterns_found': len(unique_patterns),
            'frameworks_detected': dict(frameworks),
            'sample_size': min(len(test_files), 50)
        }

        return TestAnalysis(
            framework=framework,
            conventions=conventions,
            patterns=unique_patterns,
            sample_tests=sample_tests,
            statistics=statistics
        )


def generate_test_template(
    analysis: TestAnalysis,
    feature_name: str,
    function_name: str
) -> str:
    """
    Generate a test template based on detected patterns.

    Args:
        analysis: TestAnalysis from the codebase
        feature_name: Name of feature being tested
        function_name: Function to test

    Returns:
        Test code template as string
    """
    framework = analysis.framework.name

    if framework == 'pytest':
        template = f'''"""Tests for {feature_name}"""

import pytest
from your_module import {function_name}


def test_{function_name}_success():
    """Test {function_name} with valid input."""
    # Arrange
    expected = None  # TODO: define expected result

    # Act
    result = {function_name}()

    # Assert
    assert result == expected


def test_{function_name}_error_handling():
    """Test {function_name} error handling."""
    # Arrange
    invalid_input = None  # TODO: define invalid input

    # Act & Assert
    with pytest.raises(ValueError):
        {function_name}(invalid_input)


@pytest.fixture
def sample_data():
    """Fixture for sample test data."""
    return {{}}  # TODO: define test data
'''

    elif framework == 'unittest':
        template = f'''"""Tests for {feature_name}"""

import unittest
from your_module import {function_name}


class Test{function_name.title()}(unittest.TestCase):
    """Test cases for {function_name}."""

    def setUp(self):
        """Set up test fixtures."""
        pass  # TODO: setup test data

    def test_{function_name}_success(self):
        """Test {function_name} with valid input."""
        # Arrange
        expected = None  # TODO: define expected result

        # Act
        result = {function_name}()

        # Assert
        self.assertEqual(result, expected)

    def test_{function_name}_error_handling(self):
        """Test {function_name} error handling."""
        # Arrange
        invalid_input = None  # TODO: define invalid input

        # Act & Assert
        with self.assertRaises(ValueError):
            {function_name}(invalid_input)

    def tearDown(self):
        """Clean up after tests."""
        pass


if __name__ == '__main__':
    unittest.main()
'''

    elif framework == 'jest':
        template = f'''/**
 * Tests for {feature_name}
 */

import {{ {function_name} }} from './your-module';

describe('{function_name}', () => {{
  it('should work with valid input', () => {{
    // Arrange
    const expected = null; // TODO: define expected result

    // Act
    const result = {function_name}();

    // Assert
    expect(result).toEqual(expected);
  }});

  it('should handle errors appropriately', () => {{
    // Arrange
    const invalidInput = null; // TODO: define invalid input

    // Act & Assert
    expect(() => {function_name}(invalidInput)).toThrow();
  }});

  it('should handle edge cases', () => {{
    // TODO: add edge case tests
  }});
}});
'''

    else:
        # Generic template
        template = f'''# Tests for {feature_name}

def test_{function_name}_success():
    """Test {function_name} with valid input."""
    result = {function_name}()
    assert result is not None

def test_{function_name}_edge_cases():
    """Test {function_name} edge cases."""
    # TODO: implement edge case tests
    pass
'''

    return template


def main():
    """CLI for test analysis."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Analyze test patterns in codebase")
    parser.add_argument("directory", help="Directory to analyze")
    parser.add_argument("--output", help="Output file for analysis")
    parser.add_argument("--template", help="Generate test template for function")

    args = parser.parse_args()

    analysis = TestPatternDetector.analyze_directory(args.directory)

    if args.template:
        template = generate_test_template(analysis, args.template, args.template)
        print(template)
    else:
        output = asdict(analysis)
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(output, f, indent=2)
            print(f"Analysis written to {args.output}")
        else:
            print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
