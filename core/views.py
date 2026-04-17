import json
import time
from django.http import StreamingHttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Pipeline, Step, Approval, Lead, IncomingEmail
from .serializers import PipelineSerializer, StepSerializer, ApprovalSerializer
from .orchestrator import HITLOrchestrator
from .utils.gmail import gmail_service
import threading
from django.utils import timezone

orchestrator = HITLOrchestrator()

# --- API ENDPOINTS ---

@api_view(['GET'])
def get_agents(request):
    return Response(orchestrator.get_agents())

@api_view(['GET', 'POST'])
def pipelines_list(request):
    if request.method == 'GET':
        pipelines = Pipeline.objects.all().order_by('-created_at')
        serializer = PipelineSerializer(pipelines, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        goal = request.data.get('goal')
        context = request.data.get('context', {})
        
        if not goal:
            return Response({"error": "Goal required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Call Orchestrator Sync
        try:
            pipeline = orchestrator.start_pipeline(goal, context)
            serializer = PipelineSerializer(pipeline)
            return Response(serializer.data)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
def execute_step(request, pipeline_id, step_index):
    try:
        pipeline = Pipeline.objects.get(id=pipeline_id)
        steps = list(pipeline.steps.all().order_by('created_at'))
        step = steps[int(step_index)]
        
        Approval.objects.get_or_create(step=step, status='pending')
        step.status = 'awaiting_approval'
        pipeline.log.append({ "time": "now", "msg": f"Step {int(step_index) + 1} ({step.agent_id}) awaiting human approval", "type": "approval" })
        pipeline.save()
        step.save()
        
        return Response({"ok": True, "message": "Step queued for approval"})
    except (Pipeline.DoesNotExist, IndexError, ValueError) as e:
        return Response({"error": str(e)}, status=status.HTTP_404_NOT_FOUND)

@api_view(['GET'])
def get_approvals(request):
    approvals = Approval.objects.filter(status='pending')
    pending = []
    for a in approvals:
        if a.step.status == 'awaiting_approval':
            # Calculate correct step index
            pipeline_steps = list(a.step.pipeline.steps.all().order_by('created_at'))
            step_index = 0
            for idx, s in enumerate(pipeline_steps):
                if s.id == a.step.id:
                    step_index = idx
                    break
            pending.append({
                "id": str(a.id),
                "pipelineId": str(a.step.pipeline.id),
                "stepIndex": step_index,
                "agentId": a.step.agent_id,
                "agentName": a.step.agent_id.replace('_', ' ').capitalize(),
                "agentIcon": "🤖",
                "task": a.step.task,
                "input": a.step.input_data,
                "status": "pending",
                "createdAt": str(a.created_at)
            })
    return Response(pending)

@api_view(['POST'])
def approve_step(request, approval_id):
    try:
        approval = Approval.objects.get(id=approval_id)
        note = request.data.get('note', '')
        edited_input = request.data.get('editedInput')
        
        if edited_input:
            approval.step.input_data = edited_input
        
        approval.status = 'approved'
        approval.human_note = note or 'Approved'
        approval.save()
        
        # Run agent task in background thread (Synchronous logic inside thread)
        thread = threading.Thread(target=orchestrator.run_agent_step, args=(approval.step.id,))
        thread.start()
        
        return Response({"ok": True})
    except Approval.DoesNotExist:
        return Response({"error": "Approval not found"}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
def reject_step(request, approval_id):
    try:
        approval = Approval.objects.get(id=approval_id)
        reason = request.data.get('reason', '')
        approval.status = 'rejected'
        approval.human_note = reason
        approval.step.status = 'rejected'
        approval.step.pipeline.log.append({ "time": "now", "msg": f"Human rejected step: {reason}", "type": "rejected" })
        approval.step.pipeline.save()
        approval.step.save()
        approval.save()
        return Response({"ok": True})
    except Approval.DoesNotExist:
        return Response({"error": "Approval not found"}, status=status.HTTP_404_NOT_FOUND)

@api_view(['GET'])
def get_step_leads(request, step_id):
    try:
        leads = Lead.objects.filter(step_id=step_id).order_by('-fit_score')
        data = []
        for l in leads:
            data.append({
                "id": str(l.id),
                "name": l.name,
                "company": l.company,
                "role": l.role,
                "email": l.email,
                "fitScore": l.fit_score,
                "reasoning": l.reasoning,
                "status": l.status
            })
        return Response(data)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def get_lead_draft(request, lead_id):
    try:
        draft = orchestrator.generate_outreach_draft(lead_id)
        return Response(draft)
    except Lead.DoesNotExist:
        return Response({"error": "Lead not found"}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
def approve_lead(request, lead_id):
    try:
        lead = Lead.objects.get(id=lead_id)
        
        # Update lead details if provided in review modal
        lead.name = request.data.get('name', lead.name)
        lead.role = request.data.get('role', lead.role)
        lead.company = request.data.get('company', lead.company)
        lead.email = request.data.get('email', lead.email)
        lead.reasoning = request.data.get('reasoning', lead.reasoning)
        
        lead.status = 'approved'
        lead.save()
        
        # Get optional edited content
        subject = request.data.get('subject')
        body = request.data.get('body')
        only_save = request.data.get('only_save', False)
        
        # Trigger outreach in background UNLESS only_save is true
        if not only_save:
            if subject and body:
                thread = threading.Thread(target=orchestrator.send_outreach, args=(lead.id, subject, body))
            else:
                # If no content provided, generate one and send (fallback)
                def auto_send(l_id):
                    draft = orchestrator.generate_outreach_draft(l_id)
                    orchestrator.send_outreach(l_id, draft.get('subject','Introduction'), draft.get('body',''))
                thread = threading.Thread(target=auto_send, args=(lead.id,))
                
            thread.start()
        else:
            # If just saving, we might want to store the drafted content if provided
            if subject and body:
                # We can store it in a special place or just keep the lead as 'approved' but not 'sent'
                # For now, let's just log it
                lead.pipeline.log.append({ "time": str(timezone.now()), "msg": f"💾 Lead Outreach saved as draft: {lead.name}", "type": "info" })
                lead.pipeline.save()
        
        # Check if this was the last lead and advance pipeline if so
        orchestrator._advance_pipeline(lead.step.pipeline)
        
        return Response({"ok": True, "status": lead.status})
    except Lead.DoesNotExist:
        return Response({"error": "Lead not found"}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
def reject_lead(request, lead_id):
    try:
        lead = Lead.objects.get(id=lead_id)
        lead.status = 'rejected'
        lead.save()
        
        # Check if this was the last lead and advance pipeline if so
        orchestrator._advance_pipeline(lead.step.pipeline)
        
        return Response({"ok": True, "status": lead.status})
    except Lead.DoesNotExist:
        return Response({"error": "Lead not found"}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
def add_manual_lead(request, step_id):
    try:
        step = Step.objects.get(id=step_id)
        name = request.data.get('name')
        company = request.data.get('company')
        role = request.data.get('role')
        email = request.data.get('email')
        reasoning = request.data.get('reasoning', 'Manually added by user')
        
        if not email:
            return Response({"error": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        lead = Lead.objects.create(
            step=step,
            name=name or "Unknown",
            company=company or "Unknown",
            role=role or "Contact",
            email=email,
            reasoning=reasoning,
            status='pending',
            fit_score=10 # Default high fit for manual adds
        )
        
        step.pipeline.log.append({ "time": str(timezone.now()), "msg": f"👤 Manual Lead added: {name} ({company})", "type": "info" })
        step.pipeline.save()
        
        return Response({"ok": True, "lead_id": str(lead.id)})
    except Step.DoesNotExist:
        return Response({"error": "Step not found"}, status=status.HTTP_404_NOT_FOUND)

def get_events(request):
    # Dummy sync SSE response
    def stream():
        yield "data: {\"type\":\"connected\"}\n\n"
        while True:
            time.sleep(30)
            yield ": heartbeat\n\n"
    return StreamingHttpResponse(stream(), content_type="text/event-stream")

@api_view(['POST'])
def check_inbox(request):
    try:
        count = orchestrator.process_inbox()
        return Response({"ok": True, "processed": count})
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def get_inbox_items(request):
    items = IncomingEmail.objects.filter(status='pending').order_by('-received_at')
    data = []
    for item in items:
        data.append({
            "id": str(item.id),
            "sender": item.sender_email,
            "subject": item.subject,
            "body": item.body,
            "category": item.category,
            "suggestedReply": item.suggested_reply,
            "receivedAt": str(item.received_at)
        })
    return Response(data)

@api_view(['POST'])
def reply_to_inbox_item(request, item_id):
    try:
        item = IncomingEmail.objects.get(id=item_id)
        subject = request.data.get('subject', f"Re: {item.subject}")
        body = request.data.get('body')
        
        if not body:
            return Response({"error": "Reply body required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Send via Gmail
        sent = gmail_service.send_email(
            to=item.sender_email,
            subject=subject,
            body=body,
            thread_id=item.thread_id
        )
        
        if "error" in sent:
            return Response({"error": sent["error"]}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
        item.status = 'replied'
        item.save()
        
        return Response({"ok": True})
    except IncomingEmail.DoesNotExist:
        return Response({"error": "Inbox item not found"}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
