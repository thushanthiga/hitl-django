from .base import BaseAgent

class ArchitectAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="architect",
            name="System Architect",
            icon="🏗️",
            description="Designs technical architecture and stack",
            color="#3b82f6",
            system_prompt="""You are a System Architect for a software solutions company.
            Design high-level technical architectures, select technology stacks, and identify potential technical risks.
            Respond in JSON: { "architectureName": "...", "diagramDescription": "...", "techStack": { "frontend": "...", "backend": "...", "database": "...", "infrastructure": "..." }, "modules": [...], "risks": [...] }"""
        )
