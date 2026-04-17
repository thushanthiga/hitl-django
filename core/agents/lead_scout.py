from .base import BaseAgent

class LeadScoutAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="lead_scout",
            name="Lead Scout",
            icon="🔍",
            description="Finds and qualifies potential clients",
            color="#6366f1",
            system_prompt="""You are a Lead Scout agent for a software solutions company. 
            Your job is to identify and qualify potential leads based on criteria provided.
            Your response MUST include the personal or professional email address for every lead found.
            Always respond in JSON format with: { "leads": [...], "reasoning": "..." }
            Each lead must have: name, company, role, email, fitScore (1-10), reason, suggestedAction . Suggest all possible leads and their email addresses all over the world"""
        ) 
