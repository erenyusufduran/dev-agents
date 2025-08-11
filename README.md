# Dev Agents (Azure AI Foundry)

## Quickstart
1) `cp .env.example .env` and fill values.
2) `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3) `python -m src.docs_agent`
4) `python -m src.dev_agent`

Outputs land in `out_docs/` for inspection. Replace `open_pr` with real Git API when ready.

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

## Agent roles
- Docs Agent (`src/docs_agent.py`): reads repo via `repo_search` and drafts Markdown docs. Can optionally call `open_pr`.
- Dev Agent (`src/dev_agent.py`): explores repo, proposes diffs via `propose_diff`, and can open PRs with changes.