from django.urls import path
from . import views

urlpatterns = [
    path('api/events', views.get_events, name='get_events'),
    path('api/agents', views.get_agents, name='get_agents'),
    path('api/pipelines', views.pipelines_list, name='pipelines_list'),
    path('api/pipelines/<uuid:pipeline_id>/execute/<int:step_index>', views.execute_step, name='execute_step'),
    path('api/approvals', views.get_approvals, name='get_approvals'),
    path('api/approvals/<uuid:approval_id>/approve', views.approve_step, name='approve_step'),
    path('api/approvals/<uuid:approval_id>/reject', views.reject_step, name='reject_step'),
    path('api/steps/<int:step_id>/leads', views.get_step_leads, name='get_step_leads'),
    path('api/leads/<uuid:lead_id>/approve', views.approve_lead, name='approve_lead'),
    path('api/leads/<uuid:lead_id>/reject', views.reject_lead, name='reject_lead'),
    path('api/leads/<uuid:lead_id>/draft', views.get_lead_draft, name='get_lead_draft'),
    path('api/steps/<int:step_id>/leads/add', views.add_manual_lead, name='add_manual_lead'),
    path('api/inbox/check', views.check_inbox, name='check_inbox'),
    path('api/inbox/items', views.get_inbox_items, name='get_inbox_items'),
    path('api/inbox/<uuid:item_id>/reply', views.reply_to_inbox_item, name='reply_to_inbox_item'),
]
