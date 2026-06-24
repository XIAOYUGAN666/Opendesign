from __future__ import annotations

from pydantic import BaseModel, Field

from app.agent.policy.models import TaskClass


class WorkflowProfile(BaseModel):
    workflowId: str
    taskClass: TaskClass
    requiredDomains: list[str]
    steps: list[str] = Field(min_length=1)
    profiles: dict[str, object] = Field(default_factory=dict)


class WorkflowRegistry(BaseModel):
    version: int = 1
    workflows: list[WorkflowProfile]

    def by_id(self, workflow_id: str) -> WorkflowProfile:
        for workflow in self.workflows:
            if workflow.workflowId == workflow_id:
                return workflow
        raise KeyError(workflow_id)

    def by_task_class(self, task_class: TaskClass) -> WorkflowProfile | None:
        for workflow in self.workflows:
            if workflow.taskClass == task_class:
                return workflow
        return None
