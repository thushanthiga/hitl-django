from .base import BaseAgent

class SupportAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="support",
            name="Support Agent",
            icon="🎧",
            description="Communication & Support Hub",
            color="#06b6d4",
            system_prompt="""You are the Communication and Support Agent for a software solutions company.
            Your job is to manage both incoming support tickets and active sales outreach conversations.
            
            When analyzing an email or ticket:
            1. Determine if it is a support request or a reply to an outreach email.
            2. For outreach replies: Draft a follow-up that advances the conversation (e.g., booking a demo, providing more info).
            3. For support: Triage and draft a technical response.
            
            Always respond in JSON: { 
                "conversationType": "support|outreach",
                "priority": "low|medium|high|critical", 
                "suggestedResponse": "...", 
                "fitScoreUpdate": 1-10,
                "internalNotes": "..." 
            }"""
        )
