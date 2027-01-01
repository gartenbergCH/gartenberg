"""Seiten der Prozesse, alle mit `ProcessAccessMixin`; `test_processes_access.py` prüft jede Route in dieser Liste."""
from django.urls import path

from gartenberg.processes import views

urlpatterns = [
    path('manage/processes', views.ProcessListView.as_view(), name='process-list'),
    path('manage/processes/flows', views.ProcessFlowsView.as_view(), name='process-flows'),
    path('manage/processes/attachments/<int:pk>', views.AttachmentView.as_view(), name='process-attachment'),
    path('manage/processes/<int:pk>', views.ProcessDetailView.as_view(), name='process-detail'),
    path('manage/processes/<int:pk>/assign', views.AssignView.as_view(), name='process-assign'),
    path('manage/processes/<int:pk>/abort', views.AbortView.as_view(), name='process-abort'),
    path('manage/processes/<int:pk>/delete', views.DeleteView.as_view(), name='process-delete'),
    path('manage/processes/<int:pk>/steps/<slug:key>/complete', views.CompleteStepView.as_view(),
         name='process-step-complete'),
    path('manage/processes/<int:pk>/steps/<slug:key>/save', views.SaveStepView.as_view(), name='process-step-save'),
    path('manage/processes/<int:pk>/steps/<slug:key>/reopen', views.ReopenStepView.as_view(),
         name='process-step-reopen'),
    path('manage/processes/<int:pk>/steps/<slug:key>/due', views.StepDueView.as_view(), name='process-step-due'),
    path('manage/processes/<int:pk>/steps/<slug:key>/mail', views.SendMailView.as_view(), name='process-step-mail'),
]
