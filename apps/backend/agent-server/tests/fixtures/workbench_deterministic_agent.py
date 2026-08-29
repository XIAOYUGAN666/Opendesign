from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeListChatModel


model = FakeListChatModel(
    responses=[
        "OpenDesign deterministic streamed answer for Workbench verification."
    ],
    sleep=0.02,
)

agent = create_agent(model=model, tools=[])
