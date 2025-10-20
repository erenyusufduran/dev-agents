"""
Tests for test pattern analyzer
"""

import pytest
from pathlib import Path

from src.common.test_analyzer import (
    TestPatternDetector,
    generate_test_template
)


class TestTestPatternDetector:
    """Test pattern detection functionality."""

    def test_is_test_file_pytest(self):
        """Test identification of pytest test files."""
        assert TestPatternDetector.is_test_file("test_user.py")
        assert TestPatternDetector.is_test_file("user_test.py")
        assert TestPatternDetector.is_test_file("tests.py")
        assert TestPatternDetector.is_test_file("tests/test_models.py")
        assert not TestPatternDetector.is_test_file("user.py")
        assert not TestPatternDetector.is_test_file("models.py")

    def test_is_test_file_jest(self):
        """Test identification of Jest test files."""
        assert TestPatternDetector.is_test_file("user.test.ts")
        assert TestPatternDetector.is_test_file("user.spec.ts")
        assert TestPatternDetector.is_test_file("__tests__/user.ts")
        assert not TestPatternDetector.is_test_file("user.ts")

    def test_detect_pytest_framework(self):
        """Test pytest framework detection."""
        code = '''
import pytest

@pytest.fixture
def user():
    return {"name": "John"}

def test_user_name(user):
    assert user["name"] == "John"
'''
        framework = TestPatternDetector.detect_framework(code, "test_user.py")

        assert framework.name == "pytest"
        assert framework.confidence > 0.5

    def test_detect_unittest_framework(self):
        """Test unittest framework detection."""
        code = '''
import unittest

class TestUser(unittest.TestCase):
    def test_name(self):
        self.assertEqual("John", "John")
'''
        framework = TestPatternDetector.detect_framework(code, "test_user.py")

        assert framework.name == "unittest"
        assert framework.confidence > 0.5

    def test_detect_jest_framework(self):
        """Test Jest framework detection."""
        code = '''
describe('User', () => {
    it('should have a name', () => {
        expect(user.name).toBe('John');
    });

    test('should be valid', () => {
        expect(user.isValid()).toBe(true);
    });
});
'''
        framework = TestPatternDetector.detect_framework(code, "user.test.ts")

        assert framework.name == "jest"
        assert framework.confidence > 0.5

    def test_detect_fixture_patterns(self):
        """Test detection of fixture patterns."""
        code = '''
import pytest

@pytest.fixture
def database():
    return Database()

@pytest.fixture(scope="session")
def app():
    return create_app()
'''
        patterns = TestPatternDetector.detect_patterns(code)

        fixture_patterns = [p for p in patterns if p.pattern_type == "fixture"]
        assert len(fixture_patterns) > 0
        assert any("fixture" in p.name for p in fixture_patterns)

    def test_detect_mock_patterns(self):
        """Test detection of mock patterns."""
        code = '''
from unittest.mock import Mock, patch

@patch('module.function')
def test_with_mock(mock_func):
    mock_func.return_value = 42
    result = my_function()
    assert result == 42
'''
        patterns = TestPatternDetector.detect_patterns(code)

        mock_patterns = [p for p in patterns if p.pattern_type == "mock"]
        assert len(mock_patterns) > 0

    def test_detect_assertion_patterns(self):
        """Test detection of assertion patterns."""
        code = '''
def test_assertions():
    assert 1 + 1 == 2
    assert True
    assert value is not None
'''
        patterns = TestPatternDetector.detect_patterns(code)

        assertion_patterns = [p for p in patterns if p.pattern_type == "assertion"]
        assert len(assertion_patterns) > 0

    def test_analyze_test_conventions_pytest(self, tmp_path):
        """Test analyzing pytest conventions."""
        # Create test files
        (tmp_path / "test_user.py").write_text("def test_user(): pass")
        (tmp_path / "test_order.py").write_text("def test_order(): pass")

        test_files = [str(tmp_path / "test_user.py"), str(tmp_path / "test_order.py")]
        conventions = TestPatternDetector.analyze_test_conventions(test_files)

        assert "test_*" in conventions.naming_patterns or "test_*.ext" in conventions.file_patterns

    def test_analyze_test_conventions_jest(self, tmp_path):
        """Test analyzing Jest conventions."""
        # Create test files
        (tmp_path / "user.test.ts").write_text("test('user', () => {});")
        (tmp_path / "order.spec.ts").write_text("test('order', () => {});")

        test_files = [str(tmp_path / "user.test.ts"), str(tmp_path / "order.spec.ts")]
        conventions = TestPatternDetector.analyze_test_conventions(test_files)

        # Should detect .test. or .spec. patterns
        patterns = conventions.file_patterns + conventions.naming_patterns
        assert any(".test." in p or ".spec." in p for p in patterns)

    def test_analyze_directory(self, tmp_path):
        """Test analyzing a directory of tests."""
        # Create test directory structure
        test_dir = tmp_path / "tests"
        test_dir.mkdir()

        # Create test files
        (test_dir / "test_user.py").write_text('''
import pytest

@pytest.fixture
def user():
    return {"name": "John"}

def test_user_creation(user):
    assert user["name"] == "John"

def test_user_validation():
    assert True
''')

        (test_dir / "test_order.py").write_text('''
import pytest

def test_order_total():
    assert 1 + 1 == 2
''')

        analysis = TestPatternDetector.analyze_directory(str(tmp_path))

        assert analysis.framework.name in ["pytest", "unknown"]
        assert analysis.statistics["total_test_files"] == 2
        assert len(analysis.patterns) > 0
        assert len(analysis.sample_tests) > 0


class TestGenerateTestTemplate:
    """Test template generation."""

    def test_generate_pytest_template(self, tmp_path):
        """Test generating pytest template."""
        from src.common.test_analyzer import TestAnalysis, TestFrameworkInfo, TestConventions

        analysis = TestAnalysis(
            framework=TestFrameworkInfo(
                name="pytest",
                confidence=1.0,
                indicators=["import pytest"]
            ),
            conventions=TestConventions(
                file_patterns=["test_*.py"],
                naming_patterns=["test_*"],
                directory_structure="tests/"
            ),
            patterns=[],
            sample_tests=[],
            statistics={}
        )

        template = generate_test_template(analysis, "user_auth", "authenticate")

        assert "import pytest" in template
        assert "def test_authenticate_success" in template
        assert "def test_authenticate_error_handling" in template
        assert "@pytest.fixture" in template

    def test_generate_unittest_template(self, tmp_path):
        """Test generating unittest template."""
        from src.common.test_analyzer import TestAnalysis, TestFrameworkInfo, TestConventions

        analysis = TestAnalysis(
            framework=TestFrameworkInfo(
                name="unittest",
                confidence=1.0,
                indicators=["import unittest"]
            ),
            conventions=TestConventions(
                file_patterns=["test_*.py"],
                naming_patterns=["test_*"],
                directory_structure="tests/"
            ),
            patterns=[],
            sample_tests=[],
            statistics={}
        )

        template = generate_test_template(analysis, "user_auth", "authenticate")

        assert "import unittest" in template
        assert "class Test" in template
        assert "def test_authenticate_success" in template
        assert "self.assertEqual" in template
        assert "def setUp" in template

    def test_generate_jest_template(self, tmp_path):
        """Test generating Jest template."""
        from src.common.test_analyzer import TestAnalysis, TestFrameworkInfo, TestConventions

        analysis = TestAnalysis(
            framework=TestFrameworkInfo(
                name="jest",
                confidence=1.0,
                indicators=["describe(", "it(", "expect("]
            ),
            conventions=TestConventions(
                file_patterns=["*.test.ts"],
                naming_patterns=["*.test.*"],
                directory_structure="__tests__/"
            ),
            patterns=[],
            sample_tests=[],
            statistics={}
        )

        template = generate_test_template(analysis, "user_auth", "authenticate")

        assert "describe(" in template
        assert "it(" in template or "test(" in template
        assert "expect(" in template


@pytest.fixture
def tmp_path(tmp_path_factory):
    """Create temporary directory for tests."""
    return tmp_path_factory.mktemp("test_test_analyzer")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
