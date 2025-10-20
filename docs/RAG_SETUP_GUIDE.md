# RAG-Powered Development Setup Guide

Complete guide to setting up and using the RAG-powered development agent.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Setup Instructions](#setup-instructions)
3. [Indexing Your Repository](#indexing-your-repository)
4. [Using the Feature Agent](#using-the-feature-agent)
5. [Best Practices](#best-practices)
6. [Troubleshooting](#troubleshooting)

## Architecture Overview

### Components

```
┌─────────────────────────────────────────────────────┐
│                  Feature Agent                       │
│  (Takes feature request, generates code + tests)    │
└────────────────┬────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────┐
│                  RAG System                          │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │ Text Search  │  │Code Structure│  │  Vector   │ │
│  │   (BM25)     │  │   Analysis   │  │Embeddings │ │
│  └──────────────┘  └──────────────┘  └───────────┘ │
└────────────────┬────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────┐
│               Local Index Files                      │
│  - corpus.jsonl (text chunks + embeddings)          │
│  - code_structure.jsonl (classes, functions)        │
│  - test_analysis.json (test patterns)               │
└─────────────────────────────────────────────────────┘
```

### How It Works

1. **Indexing Phase**:
   - Scans repository files
   - Creates text chunks (2000 chars with 200 char overlap)
   - Analyzes code structure (AST parsing for Python, regex for TS/JS)
   - Detects test patterns and frameworks
   - Generates embeddings (optional, requires OpenAI API key)

2. **Feature Request Phase**:
   - Agent receives feature description
   - Searches index for relevant code using hybrid search (BM25 + vector similarity)
   - Analyzes code patterns and conventions
   - Finds test patterns
   - Generates implementation following existing patterns
   - Generates tests matching test framework
   - Optionally creates PR

## Setup Instructions

### Prerequisites

- Python 3.8+
- Azure AI Foundry project
- Azure OpenAI deployment
- (Optional) OpenAI API key for embeddings

### Step 1: Environment Configuration

Create `.env` file:

```bash
# Required
AZURE_AIFOUNDRY_PROJECT_ENDPOINT=https://your-project.api.azureml.ms
AZURE_OPENAI_DEPLOYMENT=gpt-4o

# Optional - for embeddings (more accurate search)
OPENAI_API_KEY=sk-...

# Optional - for Azure Search (cloud-based)
AZURE_SEARCH_ENDPOINT=https://your-search.search.windows.net
AZURE_SEARCH_INDEX=your-index
AZURE_SEARCH_KEY=...

# Optional - for PR creation
AZDO_ORG=your-org
AZDO_PROJECT=your-project
AZDO_REPO_ID=your-repo-id
AZDO_PAT=your-personal-access-token
AZDO_BASE_BRANCH=main
```

### Step 2: Install Dependencies

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Step 3: Verify Setup

```bash
python rag_dev.py --help
```

## Indexing Your Repository

### Basic Indexing

Index a repository with default settings:

```bash
python rag_dev.py index /path/to/your/repo
```

This will:
- Index .md, .py, .ts, .tsx, .js, .go files
- Create text chunks
- Analyze code structure
- Detect test patterns
- Generate embeddings (if OPENAI_API_KEY is set)
- Save to `./local_index/`

### Custom Extensions

Index specific file types:

```bash
python rag_dev.py index /path/to/repo --exts .py .js .java .cpp
```

### Without Embeddings

Skip embeddings for faster indexing (less accurate search):

```bash
python rag_dev.py index /path/to/repo --no-embeddings
```

### Custom Output Directory

```bash
python rag_dev.py index /path/to/repo --output /path/to/index
```

### Index Multiple Repositories

You can index multiple repositories and combine them:

```bash
# Index backend
python rag_dev.py index ./backend --output ./index/backend

# Index frontend
python rag_dev.py index ./frontend --output ./index/frontend

# Use LOCAL_INDEX_DIR to specify which to use
export LOCAL_INDEX_DIR=./index/backend
python rag_dev.py feature "Add authentication"
```

## Using the Feature Agent

### Basic Usage

```bash
python rag_dev.py feature "Add pagination to user list API"
```

### With Automatic PR

```bash
python rag_dev.py feature "Add email validation" --auto-pr
```

### Quiet Mode (Minimal Output)

```bash
python rag_dev.py feature "Add logging" --quiet
```

### Complex Examples

#### Example 1: REST API Endpoint

```bash
python rag_dev.py feature "Add GET /api/users/:id/orders endpoint with filtering and pagination"
```

Expected output:
- Implementation in appropriate route file
- Database query with pagination
- Tests for happy path, edge cases, errors
- Following existing API patterns

#### Example 2: Data Validation

```bash
python rag_dev.py feature "Add validation for user email, phone, and age fields"
```

Expected output:
- Validation functions or classes
- Integration with existing validation system
- Unit tests for each validator
- Edge case tests (invalid formats, edge values)

#### Example 3: Background Job

```bash
python rag_dev.py feature "Add background job to send daily email reports"
```

Expected output:
- Job class/function following existing job patterns
- Email template
- Configuration for scheduling
- Tests with mocked email service

## Best Practices

### 1. Index Before Requesting Features

Always index your repository before making feature requests:

```bash
# Good workflow
python rag_dev.py index .
python rag_dev.py feature "Add feature X"

# Bad workflow
python rag_dev.py feature "Add feature X"  # No index exists!
```

### 2. Be Specific in Feature Descriptions

Better feature descriptions lead to better results:

```bash
# Good
python rag_dev.py feature "Add JWT authentication middleware to Express routes"

# Too vague
python rag_dev.py feature "Add auth"
```

### 3. Re-index After Major Changes

Re-index when you:
- Add new files or modules
- Change testing frameworks
- Refactor code structure
- Want agent to learn new patterns

```bash
python rag_dev.py index . --output ./local_index
```

### 4. Review Generated Code

Always review the agent's output:
- Verify it follows your actual patterns
- Check for security issues
- Ensure tests are comprehensive
- Validate business logic

### 5. Use Embeddings for Better Results

Embeddings provide semantic search, leading to better code discovery:

```bash
# Set in .env
OPENAI_API_KEY=sk-...

# Index with embeddings
python rag_dev.py index .
```

### 6. Analyze Tests First

Understand your test patterns before generating features:

```bash
python rag_dev.py analyze-tests .
```

This shows what framework and patterns the agent will use.

## Troubleshooting

### Issue: "No index found"

**Solution**: Index your repository first:

```bash
python rag_dev.py index .
```

### Issue: "Agent not finding relevant code"

**Possible causes**:
1. Index is outdated - re-index the repository
2. No embeddings - add OPENAI_API_KEY and re-index
3. Feature description too vague - be more specific

**Solution**:
```bash
# Re-index with embeddings
export OPENAI_API_KEY=sk-...
python rag_dev.py index . --output ./local_index

# Be more specific
python rag_dev.py feature "Add JWT token validation to /api/auth routes using jsonwebtoken library"
```

### Issue: "Generated tests don't match my framework"

**Solution**: Verify test detection:

```bash
# Check what framework was detected
python rag_dev.py analyze-tests .

# If wrong, ensure you have test files indexed
python rag_dev.py index . --exts .py .ts .test.ts .spec.ts
```

### Issue: "Agent generates code in wrong location"

**Solution**:
1. Provide more context in your request:
   ```bash
   python rag_dev.py feature "Add user validation in src/validators/user.ts"
   ```

2. Or review and move the code manually

### Issue: "Embeddings taking too long"

**Solution**: Use smaller batch size or skip embeddings:

```bash
# Smaller batch
python rag_dev.py index . --batch 16

# Skip embeddings (faster, less accurate)
python rag_dev.py index . --no-embeddings
```

### Issue: "Out of memory during indexing"

**Solution**:
1. Index only necessary file types:
   ```bash
   python rag_dev.py index . --exts .py .ts
   ```

2. Use --no-embeddings to reduce memory:
   ```bash
   python rag_dev.py index . --no-embeddings
   ```

3. Index subdirectories separately:
   ```bash
   python rag_dev.py index ./src --output ./index/src
   python rag_dev.py index ./tests --output ./index/tests
   ```

## Advanced Usage

### Using Code Analysis Directly

```bash
# Analyze single file
python rag_dev.py analyze-code ./src/models/user.py

# Analyze directory
python rag_dev.py analyze-code ./src --output analysis.json
```

### Using Test Analysis Directly

```bash
# Analyze test patterns
python rag_dev.py analyze-tests . --output test_patterns.json
```

### Programmatic Usage

You can also use the components programmatically:

```python
from src.feature_agent import run_feature_request

result = run_feature_request(
    feature_request="Add user authentication",
    auto_pr=False,
    interactive=True
)

print(result)
```

### Custom Index Directory

```python
import os
os.environ["LOCAL_INDEX_DIR"] = "/path/to/custom/index"

from src.feature_agent import run_feature_request
# ... use as normal
```

## Performance Tips

1. **Indexing Performance**:
   - Use `--no-embeddings` for 10x faster indexing
   - Limit file extensions to what you need
   - Use larger batch sizes on powerful machines

2. **Search Performance**:
   - Embeddings are slower but more accurate
   - BM25 (no embeddings) is faster but keyword-based
   - Hybrid (both) gives best results

3. **Agent Performance**:
   - More specific requests = faster responses
   - Smaller codebases = faster searches
   - Better index = fewer iterations

## Next Steps

1. Index your repository
2. Try a simple feature request
3. Review the generated code and tests
4. Iterate on your feature descriptions
5. Configure auto-PR for streamlined workflow

For more examples, see the main README.md.
