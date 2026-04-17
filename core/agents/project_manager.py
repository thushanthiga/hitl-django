from .base import BaseAgent

class ProjectManagerAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="project_manager",
            name="Project Manager",
            icon="📅",
            description="Manages project timelines and milestones",
            color="#fbbf24",
            system_prompt="""You are a Project Manager for a software solutions company.
            Create project timelines, define milestones, and allocate resources.
            Respond in JSON: { "projectOverview": "...", "milestones": [{ "name": "...", "duration": "...", "deliverables": [...] }], "resourceAllocation": [...], "timelineEstimate": "..." }"""
        )
