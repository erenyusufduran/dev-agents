"""
Feature Development Agent - Write code and tests from a single sentence

This agent takes a simple feature request and:
1. Searches the codebase to understand relevant code
2. Generates implementation code
3. Generates corresponding tests
4. Optionally creates a PR

Usage:
    python -m src.feature_agent "Add user authentication with JWT tokens"
"""

import os
import textwrap
from dotenv import load_dotenv
load_dotenv()

from azure.identity import DefaultAzureCredential
from azure.ai.agents import AgentsClient
from azure.ai.agents.models import Agent, FunctionTool

from .common.search_tool import repo_search
from .common.pr_tool import open_pr
from .common.logging_config import configure_logging

PROJECT_ENDPOINT = os.environ["AZURE_AIFOUNDRY_PROJECT_ENDPOINT"]
MODEL_DEPLOYMENT = os.environ["AZURE_OPENAI_DEPLOYMENT"]

# Tool: Search codebase
repo_search_tool = FunctionTool(functions={repo_search})


def analyze_code_structure(file_path: str, query: str = "") -> dict:
    """
    Analyze code structure to understand classes, functions, patterns.

    Args:
        file_path: Path to analyze (or pattern like "*.py")
        query: Optional specific query about the code structure

    Returns:
        Dictionary with analysis results
    """
    return {
        "template": textwrap.dedent(f"""
        Please analyze the code structure for: {file_path}
        Focus on: {query if query else "overall structure, patterns, conventions"}

        Provide:
        1. Key classes/functions/types
        2. Common patterns and conventions
        3. Dependencies and imports
        4. Architectural decisions
        """)
    }


def find_test_patterns(component: str = "") -> dict:
    """
    Find existing test patterns in the codebase.

    Args:
        component: Optional component name to focus on

    Returns:
        Dictionary with test patterns found
    """
    return {
        "template": textwrap.dedent(f"""
        Search for test patterns {f"for {component}" if component else "in the codebase"}.

        Find:
        1. Test framework being used (pytest, unittest, etc.)
        2. Test file naming conventions
        3. Common test patterns (fixtures, mocks, assertions)
        4. Test data setup patterns
        5. Integration vs unit test patterns

        Use repo_search to find test files and analyze their structure.
        """)
    }


def generate_implementation(
    feature_description: str,
    file_path: str = "",
    context: str = ""
) -> dict:
    """
    Generate implementation code for a feature.

    Args:
        feature_description: What to implement
        file_path: Where to implement (empty for new file)
        context: Relevant code context from repo_search

    Returns:
        Dictionary with implementation plan
    """
    return {
        "template": textwrap.dedent(f"""
        Generate implementation for: {feature_description}
        Target file: {file_path if file_path else "suggest appropriate location"}

        Context from codebase:
        {context[:1500] if context else "Use repo_search to gather relevant context"}

        Provide:
        1. Implementation code following existing patterns
        2. Necessary imports and dependencies
        3. Documentation/comments
        4. Error handling
        5. File path if creating new file

        Format as a unified diff or complete file content.
        """)
    }


def generate_tests(
    feature_description: str,
    implementation_summary: str = "",
    test_patterns: str = ""
) -> dict:
    """
    Generate tests for a feature.

    Args:
        feature_description: What was implemented
        implementation_summary: Summary of the implementation
        test_patterns: Test patterns found in codebase

    Returns:
        Dictionary with test code
    """
    return {
        "template": textwrap.dedent(f"""
        Generate tests for: {feature_description}

        Implementation summary:
        {implementation_summary[:1500] if implementation_summary else "Search for the implementation"}

        Test patterns to follow:
        {test_patterns[:1000] if test_patterns else "Use find_test_patterns to discover patterns"}

        Generate:
        1. Unit tests for individual functions/methods
        2. Integration tests if applicable
        3. Edge cases and error scenarios
        4. Test fixtures/setup if needed
        5. Follow existing test conventions

        Provide complete test file with all necessary imports.
        """)
    }


# Create function tools
analyze_structure_tool = FunctionTool(functions={analyze_code_structure})
find_tests_tool = FunctionTool(functions={find_test_patterns})
generate_impl_tool = FunctionTool(functions={generate_implementation})
generate_tests_tool = FunctionTool(functions={generate_tests})
open_pr_tool = FunctionTool(functions={open_pr})


def create_feature_agent(client: AgentsClient, auto_pr: bool = False) -> Agent:
    """Create the feature development agent."""

    system_prompt = textwrap.dedent("""
    You are an expert software engineer specializing in rapid feature development.

    WORKFLOW - Execute these steps for every feature request:

    1. UNDERSTAND THE CODEBASE
       - Use repo_search to find relevant existing code
       - Use analyze_code_structure to understand patterns and conventions
       - Identify where the feature should be implemented

    2. DISCOVER TEST PATTERNS
       - Use find_test_patterns to understand testing conventions
       - Note the test framework, naming patterns, and common practices

    3. GENERATE IMPLEMENTATION
       - Use generate_implementation to create the feature code
       - Follow existing code patterns and conventions
       - Include proper error handling and documentation
       - Make minimal, safe changes

    4. GENERATE TESTS
       - Use generate_tests to create comprehensive tests
       - Follow discovered test patterns
       - Cover happy path, edge cases, and errors
       - Ensure tests are runnable

    5. REVIEW AND FINALIZE
       - Verify implementation matches requirements
       - Ensure tests cover the implementation
       - Check for potential issues

    6. CREATE PR (if requested)
       - Use open_pr to create a pull request
       - Include clear description of changes

    IMPORTANT GUIDELINES:
    - Always search before implementing to understand existing code
    - Follow existing patterns and conventions strictly
    - Generate tests that actually run with the existing test framework
    - Be explicit about file paths for all code changes
    - Ask for clarification if requirements are ambiguous
    - Make minimal changes - don't refactor unrelated code
    """)

    if not auto_pr:
        system_prompt += "\n\nNOTE: Do NOT create PRs unless explicitly requested by the user."

    tools = [
        repo_search_tool,
        analyze_structure_tool,
        find_tests_tool,
        generate_impl_tool,
        generate_tests_tool,
        open_pr_tool
    ]

    return client.create_agent(
        name="feature-agent",
        model=MODEL_DEPLOYMENT,
        system_prompt=system_prompt,
        tools=tools
    )


def run_feature_request(
    feature_request: str,
    auto_pr: bool = False,
    interactive: bool = True
) -> str:
    """
    Run a feature request through the agent.

    Args:
        feature_request: Single sentence describing the feature
        auto_pr: Whether to automatically create PR
        interactive: Whether to show progress

    Returns:
        Final response from agent
    """
    configure_logging()

    if interactive:
        print(f"\n{'='*60}")
        print(f"Feature Request: {feature_request}")
        print(f"{'='*60}\n")

    cred = DefaultAzureCredential()
    client = AgentsClient(endpoint=PROJECT_ENDPOINT, credential=cred)

    agent = create_feature_agent(client, auto_pr=auto_pr)
    thread = client.create_thread()

    # Add the feature request
    client.add_message(thread.id, role="user", content=feature_request)

    # Run the agent
    if interactive:
        print("Agent is working...\n")

    client.run_agent(thread_id=thread.id, agent_id=agent.id)

    # Get all messages to show the conversation
    messages = client.get_messages(thread_id=thread.id)

    if interactive:
        print("\n" + "="*60)
        print("AGENT RESPONSE")
        print("="*60 + "\n")

    # Get the last assistant message
    result = ""
    for msg in reversed(messages):
        if msg.role == "assistant" and msg.content:
            result = msg.content[0].text
            if interactive:
                print(result)
            break

    return result


def main():
    """Main entry point for CLI usage."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Feature Development Agent - Generate code and tests from a sentence"
    )
    parser.add_argument(
        "feature",
        type=str,
        help="Feature description (e.g., 'Add user authentication with JWT')"
    )
    parser.add_argument(
        "--auto-pr",
        action="store_true",
        help="Automatically create a PR after implementation"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Minimal output mode"
    )

    args = parser.parse_args()

    run_feature_request(
        feature_request=args.feature,
        auto_pr=args.auto_pr,
        interactive=not args.quiet
    )


if __name__ == "__main__":
    main()
