from django.urls import path
from .views import ProcessMessageView, TaskStatusView

urlpatterns = [
    path("process/", ProcessMessageView.as_view(), name="api-process"),
    path("status/<uuid:task_id>/", TaskStatusView.as_view(), name="api-status"),
]
