import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # --- AI Settings (OpenAI) ---
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "demo")
    AI_MODEL = os.getenv("AI_MODEL", "gpt-4o")
    
    # --- Integration Settings (Software Solutions Company) ---
    
    # Gmail Integration (Google OAuth2)
    GMAIL_CLIENT_ID = os.getenv("GMAIL_CLIENT_ID", "")
    GMAIL_CLIENT_SECRET = os.getenv("GMAIL_CLIENT_SECRET", "")
    GMAIL_REFRESH_TOKEN = os.getenv("GMAIL_REFRESH_TOKEN", "")
    FROM_EMAIL = "outreach@yourcompany.com"
    
    # Human-in-the-Loop Notifications (Slack/Discord Webhooks)
    SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
    
    # Project Tracking (Linear/Trello)
    PM_TRACKER_API_KEY = os.getenv("LINEAR_API_KEY", "")
    
    # --- System Settings ---
    DEBUG = os.getenv("DJANGO_DEBUG", "True") == "True"
    PORT = int(os.getenv("PORT", 8000))
    SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-your-secret-here")

# Initialize shared configuration
config = Config()
