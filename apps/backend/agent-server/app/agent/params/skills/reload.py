"""Refresh checkpointed skill metadata at the official SkillsMiddleware slot."""

from deepagents.middleware.skills import SkillsMiddleware


class RefreshingSkillsMiddleware(SkillsMiddleware):
    def __init__(self, *, backend, sources, **kwargs):
        # Sources come from the frozen snapshot owner. Resource directory names
        # and skill frontmatter never expand this trusted discovery boundary.
        super().__init__(backend=backend, sources=sources, **kwargs)
        self._source_backend = backend

    @property
    def name(self) -> str:
        # create_deep_agent replaces its built-in middleware at this public name.
        return "SkillsMiddleware"

    def before_agent(self, state, runtime, config):
        return self._merge([
            SkillsMiddleware(backend=self._source_backend, sources=[source]).before_agent(
                {**state, "skills_metadata": None}, runtime, config)
            for source in self.sources
        ])

    async def abefore_agent(self, state, runtime, config):
        updates = []
        for source in self.sources:
            updates.append(await SkillsMiddleware(backend=self._source_backend, sources=[source]).abefore_agent(
                {**state, "skills_metadata": None}, runtime, config))
        return self._merge(updates)

    @staticmethod
    def _merge(updates):
        skills, errors = {}, []
        for update in updates:
            for skill in update["skills_metadata"]:
                skills[skill["path"]] = skill
            errors.extend(update["skills_load_errors"])
        return {"skills_metadata": list(skills.values()), "skills_load_errors": errors}
