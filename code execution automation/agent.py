import json
import os
from langchain.agents import initialize_agent, AgentType
from langchain_anthropic import ChatAnthropic
from pydantic import Field
from dotenv import load_dotenv
from tools.execute_with_trace import ExecuteWithTraceTool

# from tolls import ErrorHandlerTool
load_dotenv()

def create_agent():
    """
    Creates and initializes the LangChain agent with Claude Opus 4.1.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    
    llm = ChatAnthropic(model="claude-sonnet-4-5-20250929", temperature=0, anthropic_api_key=api_key)


    tools = [ExecuteWithTraceTool()]

    agent_executor = initialize_agent(
        tools,
        llm,
        agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
        verbose=True,
        handle_parsing_errors=True
    )

    return agent_executor
