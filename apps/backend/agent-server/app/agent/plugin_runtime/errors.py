class PluginRuntimeError(RuntimeError):
    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


class PluginAdmissionError(PluginRuntimeError):
    """The requested tool was no longer eligible before dispatch."""
