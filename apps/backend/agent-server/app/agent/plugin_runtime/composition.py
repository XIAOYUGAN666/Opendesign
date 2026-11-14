from app.agent.plugin_runtime.admission.journal import AdmissionJournal


class PluginRuntimeComposition:
    def __init__(self):
        self.admissions = AdmissionJournal()
        self.logical_scopes = {}
        self.local_runtime = None


_composition = PluginRuntimeComposition()


def get_plugin_runtime_composition() -> PluginRuntimeComposition:
    return _composition
