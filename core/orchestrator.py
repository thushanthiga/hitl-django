import os
import json
import time
from typing import Dict, Any, List
from django.conf import settings
from .models import Pipeline, Step, Approval, Lead, OutreachEmail, EmailConversation, IncomingEmail
from .utils.gmail import gmail_service
from .agents.lead_scout import LeadScoutAgent
from .agents.outreach import OutreachAgent
from .agents.proposal import ProposalAgent
from .agents.support import SupportAgent
from .agents.marketing import MarketingAgent
from .agents.reporting import ReportingAgent
from .agents.architect import ArchitectAgent
from .agents.project_manager import ProjectManagerAgent
from .agents.inbox import InboxAgent
from openai import OpenAI
from .config import config
import httpx
from datetime import datetime
from django.utils import timezone
import threading

class HITLOrchestrator:
    def __init__(self):
        # Initialize agents
        self.agents = {
            "lead_scout": LeadScoutAgent(),
            "outreach": OutreachAgent(),
            "proposal": ProposalAgent(),
            "support": SupportAgent(),
            "marketing": MarketingAgent(),
            "reporting": ReportingAgent(),
            "architect": ArchitectAgent(),
            "project_manager": ProjectManagerAgent(),
            "inbox": InboxAgent()
        }
        
        # OpenAI Sync Client
        self.client = OpenAI(api_key=config.OPENAI_API_KEY) if config.OPENAI_API_KEY != "demo" else None
        
    def get_agents(self):
        return {id: agent.to_dict() for id, agent in self.agents.items()}

    def _plan_pipeline(self, goal, context):
        agent_list = "\n".join([f"{a.id}: {a.description}" for a in self.agents.values()])
        prompt = f"""You are an AI Orchestrator for a software solutions company.
        
Available agents:
{agent_list}

Goal: {goal}
Context: {json.dumps(context)}

Plan a sequence of agent tasks to achieve this goal. 
NOTE: 'lead_scout' already handles individual, human-approved email drafting. 
DO NOT plan a separate 'outreach' step if the goal is finding and contacting leads.
Respond ONLY in JSON: {{ "steps": [{{ "agentId": "...", "task": "...", "input": "...", "dependsOn": [] }}] }}
Keep it to 1-2 steps maximum."""

        if not self.client:
            # Mock fallback plan
            return {
                "steps": [
                    { "agentId": "lead_scout", "task": f"Find and contact qualified leads for: {goal}", "input": json.dumps(context), "dependsOn": [] }
                ]
            }

        try:
            message = self.client.chat.completions.create(
                model=config.AI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                response_format={ "type": "json_object" }
            )
            text = message.choices[0].message.content
            return json.loads(text or "{}")
        except Exception as e:
            print(f"Error planning pipeline: {e}")
            return { "steps": [{ "agentId": "lead_scout", "task": goal, "input": json.dumps(context), "dependsOn": [] }] }

    def start_pipeline(self, goal, context):
        # Synchronous DB operations for native Django
        pipeline = Pipeline.objects.create(goal=goal, context=context, status='planning')
        
        plan = self._plan_pipeline(goal, context)
        
        for i, step_data in enumerate(plan.get('steps', [])):
            Step.objects.create(
                pipeline=pipeline,
                agent_id=step_data['agentId'],
                task=step_data['task'],
                input_data=step_data['input'] if isinstance(step_data['input'], str) else json.dumps(step_data['input']),
                status='pending'
            )
            
        pipeline.status = 'awaiting_approval'
        pipeline.log.append({ "time": str(timezone.now()), "msg": f"Orchestrator (Sync) planned {len(plan.get('steps', []))} steps", "type": "info" })
        pipeline.save()
        return pipeline

    def _notify_human(self, message):
        if not config.SLACK_WEBHOOK_URL or not config.SLACK_WEBHOOK_URL.startswith('http'):
            return
        try:
            # Using sync httpx for simple notification
            httpx.post(config.SLACK_WEBHOOK_URL, json={"text": f"🤖 *HITL Alert*: {message}"})
        except Exception as e:
            print(f"Failed to send Slack notification: {e}")

    def run_agent_step(self, step_id):
        # Synchronous DB operations
        step = Step.objects.get(id=step_id)
        agent = self.agents.get(step.agent_id)
        
        step.status = 'running'
        step.pipeline.log.append({ "time": str(datetime.now()), "msg": f"Executing agent {step.agent_id} (Sync OpenAI)", "type": "info" })
        step.pipeline.save()
        step.save()
        
        if not self.client:
            # Mock agent result
            time.sleep(1)
            result = { "message": f"Successfully completed task: {step.task}", "status": "simulated" }
        else:
            try:
                system_prompt = agent.system_prompt
                user_msg = f"Task: {step.task}\n\nInput: {step.input_data}"
                
                message = self.client.chat.completions.create(
                    model=config.AI_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_msg}
                    ],
                    response_format={ "type": "json_object" }
                )
                text = message.choices[0].message.content
                result = json.loads(text or "{}")
            except Exception as e:
                result = { "error": str(e) }

        # Sync update
        # Sync update
        step.status = 'completed'
        step.result = result
        step.completed_at = timezone.now()
        step.pipeline.log.append({ "time": str(timezone.now()), "msg": f"Agent {step.agent_id} completed successfully (Sync)", "type": "success" })
        
        # --- NEW: Handle lead-level data for Lead Scout ---
        if step.agent_id == 'lead_scout' and 'leads' in result:
            leads_data = result.get('leads', [])
            for ld in leads_data:
                Lead.objects.create(
                    step=step,
                    name=ld.get('name', 'Unknown'),
                    company=ld.get('company'),
                    role=ld.get('role'),
                    email=ld.get('email'),
                    fit_score=ld.get('fitScore', 0),
                    reasoning=ld.get('reason'),
                    status='pending'
                )
            step.pipeline.log.append({ 
                "time": str(timezone.now()), 
                "msg": f"Scouted {len(leads_data)} individual leads. Awaiting granular approval.", 
                "type": "info" 
            })

        # --- NEW: Handle automated outreach for approved leads ---
        if step.agent_id == 'outreach':
            # Find all approved leads in this pipeline that haven't been emailed yet
            approved_leads = Lead.objects.filter(step__pipeline=step.pipeline, status='approved').exclude(emails__isnull=False)
            for lead in approved_leads:
                try:
                    # Request personalized content from OutreachAgent
                    outreach_prompt = f"Lead: {lead.name} ({lead.role} at {lead.company}). Reasoning: {lead.reasoning}"
                    message = self.client.chat.completions.create(
                        model=config.AI_MODEL,
                        messages=[
                            {"role": "system", "content": agent.system_prompt},
                            {"role": "user", "content": outreach_prompt}
                        ],
                        response_format={ "type": "json_object" }
                    )
                    content = json.loads(message.choices[0].message.content or "{}")
                    
                    # Send via Gmail
                    sent = gmail_service.send_email(
                        to=lead.email,
                        subject=content.get('subject', 'Introduction'),
                        body=content.get('body', '')
                    )
                    
                    # Record outreach
                    OutreachEmail.objects.create(
                        lead=lead,
                        subject=content.get('subject'),
                        body=content.get('body'),
                        message_id=sent.get('id'),
                        thread_id=sent.get('threadId')
                    )
                    step.pipeline.log.append({ 
                        "time": str(timezone.now()), 
                        "msg": f"Outreach sent to {lead.name} ({lead.email})", 
                        "type": "success" 
                    })
                except Exception as e:
                    print(f"Failed outreach for {lead.name}: {e}")

        step.pipeline.save()
        step.save()

        # --- AUTO-CHAIN: Queue next pending step for approval ---
        self._advance_pipeline(step.pipeline)

        return result

    def generate_outreach_draft(self, lead_id):
        """Only crafts the personalized email draft, does NOT send."""
        lead = Lead.objects.get(id=lead_id)
        agent = self.agents.get("outreach")
        pipeline = lead.step.pipeline
        identity = pipeline.context if isinstance(pipeline.context, dict) else {}
        
        try:
            outreach_prompt = f"""
            GOAL: {pipeline.goal}
            SENDER IDENTITY: {json.dumps(identity, indent=2)}
            LEAD: {lead.name} ({lead.role} at {lead.company})
            SCOUTING REASON: {lead.reasoning}
            """
            
            message = self.client.chat.completions.create(
                model=config.AI_MODEL,
                messages=[
                    {"role": "system", "content": agent.system_prompt},
                    {"role": "user", "content": outreach_prompt}
                ],
                response_format={ "type": "json_object" }
            )
            return json.loads(message.choices[0].message.content or "{}")
        except Exception as e:
            print(f"Failed draft generation for {lead.name}: {e}")
            return {"error": str(e)}

    def send_outreach(self, lead_id, subject, body):
        """Immediately sends a (potentially edited) email for a single lead."""
        lead = Lead.objects.get(id=lead_id)
        try:
            # Send via Gmail
            sent = gmail_service.send_email(to=lead.email, subject=subject, body=body)
            
            # Record outreach
            OutreachEmail.objects.create(
                lead=lead,
                subject=subject,
                body=body,
                message_id=sent.get('id'),
                thread_id=sent.get('threadId')
            )
            lead.step.pipeline.log.append({ 
                "time": str(timezone.now()), 
                "msg": f"Personalized outreach sent to {lead.name} ({lead.email})", 
                "type": "success" 
            })
            lead.step.pipeline.save()
            return True
        except Exception as e:
            print(f"Failed outreach for {lead.name}: {e}")
            return False

    def _advance_pipeline(self, pipeline):
        """Check if there's a next pending step and auto-queue it for approval (or auto-run)."""
        AUTO_RUN_AGENTS = ['lead_scout']
        steps = list(pipeline.steps.all().order_by('created_at'))
        
        last_result = None
        next_step = None
        
        for s in steps:
            if s.status == 'completed':
                last_result = s.result
                # If scouting, wait for all leads to be handled
                if s.agent_id == 'lead_scout':
                    if Lead.objects.filter(step=s, status='pending').exists():
                        return # Stay here
            elif s.status == 'pending':
                next_step = s
                break
        
        if next_step:
            if last_result:
                next_step.input_data = f"{next_step.input_data or ''}\n\n--- Context ---\n{json.dumps(last_result, indent=2)}"
            
            if next_step.agent_id in AUTO_RUN_AGENTS:
                next_step.status = 'running'
                next_step.save()
                pipeline.log.append({ "time": str(timezone.now()), "msg": f"🤖 Auto-executing agent {next_step.agent_id}", "type": "info" })
                pipeline.save()
                threading.Thread(target=self.run_agent_step, args=(next_step.id,)).start()
            else:
                Approval.objects.get_or_create(step=next_step, defaults={'status': 'pending'})
                next_step.status = 'awaiting_approval'
                next_step.save()
                pipeline.log.append({ "time": str(timezone.now()), "msg": f"⏳ Step {next_step.agent_id} is awaiting your approval", "type": "info" })
                pipeline.save()
        else:
            # Check if all steps are truly finished
            all_done = all(s.status in ('completed', 'rejected') for s in steps)
            if all_done:
                pipeline.status = 'completed'
                pipeline.log.append({ "time": str(timezone.now()), "msg": "🎉 All pipeline steps completed!", "type": "success" })
                pipeline.save()
                self._notify_human(f"Pipeline '{pipeline.goal}' has completed!")

    def process_inbox(self):
        """Fetches new emails and uses InboxAgent to categorize and draft replies."""
        new_msgs = gmail_service.list_inbox_messages(max_results=10)
        processed_count = 0
        
        for msg_meta in new_msgs:
            msg_id = msg_meta['id']
            if IncomingEmail.objects.filter(message_id=msg_id).exists():
                continue
            
            details = gmail_service.get_message_details(msg_id)
            if not details:
                continue
            
            agent = self.agents.get("inbox")
            try:
                prompt = f"Subject: {details['subject']}\nFrom: {details['from']}\nBody: {details['body']}"
                
                if not self.client:
                    # Mock result
                    result = {
                        "category": "business",
                        "suggestedReply": f"Hi {details['from']},\n\nThanks for reaching out about '{details['subject']}'. We'd love to discuss this further.",
                        "reasoning": "Detected business inquiry in mock mode."
                    }
                else:
                    message = self.client.chat.completions.create(
                        model=config.AI_MODEL,
                        messages=[
                            {"role": "system", "content": agent.system_prompt},
                            {"role": "user", "content": prompt}
                        ],
                        response_format={ "type": "json_object" }
                    )
                    result = json.loads(message.choices[0].message.content or "{}")
                
                # Save to DB
                IncomingEmail.objects.create(
                    message_id=msg_id,
                    thread_id=details['threadId'],
                    sender_email=details['from'],
                    subject=details['subject'],
                    body=details['body'],
                    category=result.get('category', 'other'),
                    suggested_reply=result.get('suggestedReply', ''),
                    received_at=timezone.now() # In real usage, parse details['internalDate']
                )
                processed_count += 1
                
            except Exception as e:
                print(f"Error processing inbox message {msg_id}: {e}")
        
        return processed_count
