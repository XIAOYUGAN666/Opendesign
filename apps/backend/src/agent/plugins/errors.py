from langchain_core.tools import ToolException

from src.agent.tools.errors import ToolErrorArtifactV1


class PluginRuntimeError(RuntimeError):
    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


class PluginAdmissionError(PluginRuntimeError):
    """The requested tool was no longer eligible before dispatch."""


class McpToolFailure(ToolException):
    def __init__(self, category: str, diagnostic: ToolErrorArtifactV1):
        super().__init__(category)
        self.diagnostic = diagnostic


class McpToolOutcomeUnknown(PluginRuntimeError):
    def __init__(self, diagnostic: ToolErrorArtifactV1):
        super().__init__("resultUnknown")
        self.diagnostic = diagnostic
