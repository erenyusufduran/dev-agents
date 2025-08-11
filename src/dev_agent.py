import os, textwrap
from dotenv import load_dotenv; load_dotenv()
from azure.identity import DefaultAzureCredential
from azure.ai.agents import AgentsClient
from azure.ai.agents.models import Agent, FunctionTool

from .common.search_tool import repo_search
from .common.pr_tool import open_pr
from .common.logging_config import configure_logging

PROJECT_ENDPOINT = os.environ["AZURE_AIFOUNDRY_PROJECT_ENDPOINT"]
MODEL_DEPLOYMENT = os.environ["AZURE_OPENAI_DEPLOYMENT"]

repo_search_tool = FunctionTool(functions={repo_search})


def propose_diff(file_path: str, current_text: str, change_request: str):
    return {"template": textwrap.dedent(f"""
    Produce a unified diff for {file_path}.
    CHANGE REQUEST:
    {change_request}

    CURRENT CONTENT (may be partial):
    {current_text[:1800]}
    """)}

propose_diff_tool = FunctionTool(functions={propose_diff})

open_pr_tool = FunctionTool(functions={open_pr})


def main(prompt: str):
    configure_logging()
    cred = DefaultAzureCredential()
    client = AgentsClient(endpoint=PROJECT_ENDPOINT, credential=cred)

    agent: Agent = client.create_agent(
        name="dev-agent",
        model=MODEL_DEPLOYMENT,
        system_prompt=(
          "You are a senior software engineer.\n"
          "Workflow:\n"
          "1) Confirm scope; 2) repo_search existing code/contracts; "
          "3) propose architecture & tests; 4) generate minimal safe diffs; "
          "5) migration + rollback; 6) on approval, open_pr."
        ),
        tools=[repo_search_tool, propose_diff_tool, open_pr_tool]
    )

    thread = client.create_thread()
    client.add_message(thread.id, role="user", content=prompt)
    client.run_agent(thread_id=thread.id, agent_id=agent.id)
    msgs = client.get_messages(thread_id=thread.id)
    print(msgs[-1].content[0].text)

if __name__ == "__main__":
    main("In billing-service add GET /invoices/export.csv with paging; produce diff + tests; do not open PR yet.")