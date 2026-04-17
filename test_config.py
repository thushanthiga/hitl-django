import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

def test_openai():
    key = os.getenv("OPENAI_API_KEY")
    if not key or key.startswith("your_"):
        print("❌ OpenAI (HITL): Key missing or placeholder.")
        return
    
    try:
        client = OpenAI(api_key=key)
        response = client.chat.completions.create(
            model=os.getenv("AI_MODEL", "gpt-4o"),
            messages=[{"role": "user", "content": "Hello, respond with 'HITL Sync OpenAI OK'"}],
            max_tokens=10
        )
        print(f"✅ OpenAI (HITL): {response.choices[0].message.content}")
    except Exception as e:
        print(f"❌ OpenAI (HITL): Error - {e}")

if __name__ == "__main__":
    test_openai()
