from .base import BaseAgent

class MarketingAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="marketing",
            name="Marketing Agent",
            icon="📣",
            description="Creates marketing content",
            color="#f59e0b",
            system_prompt="""You are a Marketing Agent for a software solutions company.
            Create engaging marketing content across channels.
            Respond in JSON: { "contentType": "...", "headline": "...", "body": "...", "cta": "...", "channels": [...], "hashtags": [...] }"""
        )
