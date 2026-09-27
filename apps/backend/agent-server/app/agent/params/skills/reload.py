"""Refresh checkpointed skill metadata at the official SkillsMiddleware slot."""

from deepagents.middleware.skills import SkillsMiddleware


class RefreshingSkillsMiddleware(SkillsMiddleware):
    @property
    def name(self) -> str:
        # create_deep_agent replaces its built-in middleware at this public name.
        return "SkillsMiddleware"

    def before_agent(self, state, runtime, config):
        return super().before_agent({**state, "skills_metadata": None}, runtime, config)

    async def abefore_agent(self, state, runtime, config):
        return await super().abefore_agent({**state, "skills_metadata": None}, runtime, config)
