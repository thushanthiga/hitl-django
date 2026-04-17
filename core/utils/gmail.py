import os
import base64
from email.mime.text import MIMEText
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from ..config import config

class GmailService:
    def __init__(self):
        self.creds = self._get_credentials()
        self.service = build('gmail', 'v1', credentials=self.creds) if self.creds else None

    def _get_credentials(self):
        if not config.GMAIL_CLIENT_ID or not config.GMAIL_CLIENT_SECRET or not config.GMAIL_REFRESH_TOKEN:
            return None
        
        return Credentials(
            token=None,
            refresh_token=config.GMAIL_REFRESH_TOKEN,
            client_id=config.GMAIL_CLIENT_ID,
            client_secret=config.GMAIL_CLIENT_SECRET,
            token_uri="https://oauth2.googleapis.com/token"
        )

    def send_email(self, to, subject, body, thread_id=None):
        if not self.service:
            print(f"Gmail Service not configured. Simulated email to {to}: {subject}")
            return {"id": "simulated_msg_id", "threadId": thread_id or "simulated_thread_id"}

        try:
            message = MIMEText(body)
            message['to'] = to
            message['from'] = config.FROM_EMAIL
            message['subject'] = subject

            raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
            body_data = {'raw': raw}
            if thread_id:
                body_data['threadId'] = thread_id

            sent_message = self.service.users().messages().send(userId='me', body=body_data).execute()
            return sent_message
        except Exception as e:
            print(f"Error sending email: {e}")
            return {"error": str(e)}

    def fetch_replies(self, thread_id):
        if not self.service:
            return []
        
        try:
            thread = self.service.users().threads().get(userId='me', id=thread_id).execute()
            messages = thread.get('messages', [])
            replies = []
            
            # Skip the first message (which is usually our outbound email)
            for msg in messages[1:]:
                # Extract snippet and payload
                payload = msg.get('payload', {})
                headers = payload.get('headers', [])
                from_email = next((h['value'] for h in headers if h['name'].lower() == 'from'), "Unknown")
                
                replies.append({
                    "id": msg['id'],
                    "from": from_email,
                    "snippet": msg.get('snippet', ''),
                    "internalDate": msg.get('internalDate')
                })
            return replies
        except Exception as e:
            print(f"Error fetching replies for thread {thread_id}: {e}")
            return []

    def list_inbox_messages(self, max_results=10):
        if not self.service:
            return []
        
        try:
            results = self.service.users().messages().list(userId='me', q='label:INBOX', maxResults=max_results).execute()
            messages = results.get('messages', [])
            return messages
        except Exception as e:
            print(f"Error listing inbox messages: {e}")
            return []

    def get_message_details(self, message_id):
        if not self.service:
            return None
        
        try:
            msg = self.service.users().messages().get(userId='me', id=message_id).execute()
            payload = msg.get('payload', {})
            headers = payload.get('headers', [])
            
            subject = next((h['value'] for h in headers if h['name'].lower() == 'subject'), "No Subject")
            from_email = next((h['value'] for h in headers if h['name'].lower() == 'from'), "Unknown")
            
            # Get body
            body = ""
            if 'parts' in payload:
                # Multi-part message
                for part in payload['parts']:
                    if part['mimeType'] == 'text/plain':
                        data = part['body'].get('data', '')
                        body = base64.urlsafe_b64decode(data).decode()
                        break
            else:
                # Single-part message
                data = payload.get('body', {}).get('data', '')
                if data:
                    body = base64.urlsafe_b64decode(data).decode()

            if not body:
                body = msg.get('snippet', '')

            return {
                "id": msg['id'],
                "threadId": msg['threadId'],
                "from": from_email,
                "subject": subject,
                "body": body,
                "snippet": msg.get('snippet', ''),
                "internalDate": msg.get('internalDate')
            }
        except Exception as e:
            print(f"Error getting message details for {message_id}: {e}")
            return None

# Singleton instance
gmail_service = GmailService()
