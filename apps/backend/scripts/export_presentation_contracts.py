"""Export the two application presentation contracts from their Python owners."""

import json

from src.agent.middleware.run_activity import RunActivityRecord
from src.agent.middleware.context_tokens import ContextUsageRecord, ContextCompactionRecord
from src.agent.middleware.file_change import FileChangeArtifactV1
from src.agent.middleware.task_sessions import TaskSessionSummary, TaskSessionTranscript
from src.agent.subagents.knowledge_researcher.schemas import KnowledgeContext, KnowledgeDelivery, KnowledgeSourceReview
from src.agent.tools.errors import ToolErrorArtifactV1
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class PresentationContract(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel)
    run_activity: RunActivityRecord
    context_usage: ContextUsageRecord
    context_compaction: ContextCompactionRecord
    file_change_artifact: FileChangeArtifactV1
    tool_error_artifact: ToolErrorArtifactV1
    task_session_summary: TaskSessionSummary
    task_session_transcript: TaskSessionTranscript
    knowledge_delivery: KnowledgeDelivery
    knowledge_context: KnowledgeContext
    knowledge_source_review: KnowledgeSourceReview


if __name__ == "__main__":
    print(json.dumps({"schema": PresentationContract.model_json_schema(by_alias=True)}))
