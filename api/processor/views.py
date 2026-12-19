from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ProcessingTask
from .serializers import ProcessRequestSerializer
from .tasks import process_message_task


class ProcessMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ProcessRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        record = ProcessingTask.objects.create(
            owner=request.user,
            email=serializer.validated_data["email"],
            message=serializer.validated_data["message"],
            status=ProcessingTask.Status.PENDING,
        )

        process_message_task.delay(str(record.task_id))

        return Response(
            {
                "task_id": str(record.task_id),
                "status": record.status,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class TaskStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, task_id):
        record = get_object_or_404(ProcessingTask, task_id=task_id)
        if record.owner_id != request.user.id:
            return Response(
                {"detail": "You do not have permission to access this task."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response(
            {
                "task_id": str(record.task_id),
                "email": record.email,
                "status": record.status,
                "result_summary": record.result_summary,
                "created_at": record.created_at,
                "updated_at": record.updated_at,
            },
            status=status.HTTP_200_OK,
        )
