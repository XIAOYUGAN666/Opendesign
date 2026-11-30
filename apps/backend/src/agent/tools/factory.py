from langchain_core.tools import BaseTool


def create_tools_param() -> list[BaseTool]:
    from src.agent.tools.web import web_fetch, web_search

    return [web_search, web_fetch]
