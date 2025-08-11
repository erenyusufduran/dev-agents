import os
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
open_pr_tool = FunctionTool(functions={open_pr})


def main(prompt: str):
    configure_logging()
    cred = DefaultAzureCredential()
    client = AgentsClient(endpoint=PROJECT_ENDPOINT, credential=cred)

    agent: Agent = client.create_agent(
        name="docs-agent",
        model=MODEL_DEPLOYMENT,
        system_prompt=(
          "You are a senior technical writer. Produce precise, current Markdown for services/APIs. "
          "First, use repo_search to gather facts; then write architecture overview, setup, env vars, runbook, ADRs. "
          "Ask before calling open_pr."
        ),
        tools=[repo_search_tool, open_pr_tool]
    )

    thread = client.create_thread()
    client.add_message(thread.id, role="user", content=prompt)
    client.run_agent(thread_id=thread.id, agent_id=agent.id)

    msgs = client.get_messages(thread_id=thread.id)
    print(msgs[-1].content[0].text)

if __name__ == "__main__":
    main("Create an Architecture Overview for 'billing-service'; propose path docs/architecture/billing.md. Use repo_search.")