from rest_framework import serializers
from .models import Pipeline, Step, Approval

class ApprovalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Approval
        fields = ['id', 'status', 'human_note', 'created_at']

class StepSerializer(serializers.ModelSerializer):
    approval = ApprovalSerializer(read_only=True)
    
    class Meta:
        model = Step
        fields = ['id', 'agent_id', 'task', 'input_data', 'status', 'result', 'error', 'completed_at', 'approval']

class PipelineSerializer(serializers.ModelSerializer):
    steps = StepSerializer(many=True, read_only=True)
    
    class Meta:
        model = Pipeline
        fields = ['id', 'goal', 'context', 'status', 'log', 'steps', 'created_at', 'updated_at']
