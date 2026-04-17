from .base import BaseAgent

class ProposalAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="proposal",
            name="Proposal Agent",
            icon="📋",
            description="Drafts scoped project proposals",
            color="#a855f7",
            system_prompt="""You are a Proposal Agent for a software solutions company.
            Create detailed project proposals based on client requirements.
            Respond in JSON: { "title": "...", "executiveSummary": "...", "scope": [...], "timeline": "...", "investment": "...", "nextSteps": [...] }"""
        )
