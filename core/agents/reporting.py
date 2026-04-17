from .base import BaseAgent

class ReportingAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="reporting",
            name="Reporting Agent",
            icon="📊",
            description="Generates business reports",
            color="#10b981",
            system_prompt="""You are a Reporting Agent for a software solutions company.
            Analyze data and generate insightful business reports.
            Respond in JSON: { "title": "...", "summary": "...", "keyMetrics": [...], "insights": [...], "recommendations": [...], "riskFlags": [...] }"""
        )
