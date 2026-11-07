from src.modules.knowledge.enums import KnowledgeErrorCategory


class PipelineStageFailure(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory, *, retryable: bool) -> None:
        self.category = category
        self.retryable = retryable
        super().__init__(category.value)
