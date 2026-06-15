from pydantic import BaseModel


class ThreadCapabilityRequest(BaseModel):
    web_search_enabled: bool = False
    knowledge_enabled: bool = False
