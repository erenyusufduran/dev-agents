# Dev Agents (Azure AI Foundry)

AI-powered development agents with RAG (Retrieval-Augmented Generation) for intelligent code generation and testing.

## Features

- **RAG-Powered Feature Development**: Generate code and tests from a single sentence
- **Code Structure Analysis**: Deep understanding of your codebase architecture
- **Automatic Test Generation**: Creates tests following your existing patterns
- **Smart Indexing**: Combines code structure, text search, and embeddings
- **Multi-language Support**: Python, TypeScript/JavaScript, and more

## Quick Start

### 1. Setup

```bash
# Clone and setup
cp .env.example .env
# Fill in your Azure AI Foundry credentials in .env

# Install dependencies
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Index Your Repository

```bash
# Index a repository for RAG
python rag_dev.py index /path/to/your/repo

# Or index the current directory
python rag_dev.py index .
```

This creates a searchable index with:
- Text chunks from all code files
- Code structure metadata (classes, functions, etc.)
- Test pattern analysis
- Semantic embeddings (optional, requires OPENAI_API_KEY)

### 3. Generate Features with Tests

```bash
# Generate a feature from a single sentence
python rag_dev.py feature "Add user authentication with JWT tokens"

# Generate and automatically create a PR
python rag_dev.py feature "Add CSV export to reports" --auto-pr
```

The agent will:
1. Search your codebase to understand existing patterns
2. Generate implementation code following your conventions
3. Create comprehensive tests matching your test framework
4. Optionally create a pull request

### Legacy Agents

The original agents are still available:

```bash
# Documentation agent
python -m src.docs_agent

# Development agent (propose diffs)
python -m src.dev_agent
```

Outputs land in `out_docs/` for inspection.

## Azure DevOps (optional) — enable real PR creation
Set these in `.env` to have `open_pr` create a branch, commit the file, and open a PR:

- `AZDO_ORG`: your organization (e.g., `myorg`)
- `AZDO_PROJECT`: your project (e.g., `MyProject`)
- `AZDO_REPO_ID`: repo GUID or name
- `AZDO_PAT`: Personal Access Token with Code (RW) + PR permissions
- `AZDO_BASE_BRANCH` (optional, default `main`)

If unset, the agent will write files to `out_docs/` locally as a safe fallback.

### AI Reviewer
- Env: `OPENAI_API_KEY`; optional `REVIEW_MODEL` (default `gpt-4o-mini`).
- One-shot AI review for a PR:
```
python -m src.common.ai_review_cli 12345
```
- Auto-review mode in background (AI produces the comment):
```
python -m src.common.monitor_prs --interval 60 --use-ai
```

### PR review (manual templates still supported)
- See `approve.md` / `reject.md` examples above.

## Search and indexing
- Cloud (optional): `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_INDEX`, `AZURE_SEARCH_KEY`
- Local fallback: Index directly from Azure DevOps repo URL:
  - `python -m src.common.ado_index https://dev.azure.com/<org>/<project>/_git/<repo> --branch main --exts .md .py .ts .tsx .go .js`
- Local from filesystem:
  - `python -m src.common.local_index /path/to/repo --exts .md .py .ts .tsx .go .js`

## Logging
- Set `LOG_LEVEL` (e.g., `DEBUG`, `INFO`) to control verbosity.

## Agent Roles

### Feature Agent (NEW - Recommended)
**Command**: `python rag_dev.py feature "description"`

The intelligent feature development agent that:
- Takes a single sentence feature request
- Uses RAG to understand your codebase
- Generates implementation following existing patterns
- Creates tests matching your test framework
- Can automatically create PRs

**Tools available**:
- `repo_search`: Search indexed codebase
- `analyze_code_structure`: Understand code patterns
- `find_test_patterns`: Discover test conventions
- `generate_implementation`: Create feature code
- `generate_tests`: Create comprehensive tests
- `open_pr`: Create pull request

### Docs Agent
**Command**: `python -m src.docs_agent`

Reads repo via `repo_search` and drafts Markdown docs. Can optionally call `open_pr`.

### Dev Agent
**Command**: `python -m src.dev_agent`

Explores repo, proposes diffs via `propose_diff`, and can open PRs with changes.

## Additional Tools

### Analyze Test Patterns

Understand test conventions in your codebase:

```bash
python rag_dev.py analyze-tests /path/to/repo
```

This shows:
- Test framework detected (pytest, unittest, jest, etc.)
- File naming conventions
- Common patterns (fixtures, mocks, assertions)
- Sample test structure

### Analyze Code Structure

Extract semantic information from code:

```bash
python rag_dev.py analyze-code /path/to/file_or_directory
```

This provides:
- Classes and methods
- Functions and parameters
- Imports and dependencies
- Code organization patterns

## How RAG Works

The RAG system creates a multi-layered index:

1. **Text Chunks**: Traditional text-based search
2. **Code Structure**: Semantic understanding of classes, functions, etc.
3. **Test Patterns**: Understanding of test conventions
4. **Vector Embeddings**: Semantic similarity search (optional)

When you request a feature:
1. Agent searches the index to find relevant code
2. Analyzes patterns and conventions
3. Generates implementation following your style
4. Creates tests using your test framework

## Examples

### Example 1: Add Authentication

```bash
# Index your web app
python rag_dev.py index ./my-web-app

# Generate authentication feature
python rag_dev.py feature "Add JWT authentication to API endpoints"
```

The agent will:
- Find existing API endpoint patterns
- Discover your authentication middleware (if any)
- Generate JWT auth implementation
- Create tests for authentication flow
- Follow your existing code style

### Example 2: Add Data Export

```bash
# Generate CSV export feature
python rag_dev.py feature "Add CSV export to user management API"
```

The agent will:
- Find user management code
- Understand data models
- Generate CSV export endpoint
- Create tests with sample data
- Match your API patterns

### Example 3: Add Validation

```bash
# Add validation with automatic PR
python rag_dev.py feature "Add email validation to registration form" --auto-pr
```

The agent will:
- Find registration form code
- Understand validation patterns
- Add email validation
- Create validation tests
- Create a pull request automatically