"""Export the two application presentation contracts from their Python owners."""
import json
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from app.agent.params.middleware.run_activity import RunActivityRecord
from app.agent.params.middleware.knowledge_citations.contract import SourcePresentation

class PresentationContract(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel)
    run_activity: RunActivityRecord
    sources: SourcePresentation

if __name__ == "__main__":
    print(json.dumps({"schema": PresentationContract.model_json_schema(by_alias=True)}))
