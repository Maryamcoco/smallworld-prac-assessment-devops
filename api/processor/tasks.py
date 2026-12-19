import time
from celery import shared_task
from django.utils import timezone
from .models import ProcessingTask


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def process_message_task(self, task_id: str) -> dict:
    try:
        record = ProcessingTask.objects.get(task_id=task_id)
    except ProcessingTask.DoesNotExist:
        return {"task_id": task_id, "status": "NOT_FOUND"}

    record.status = ProcessingTask.Status.PROCESSING
    record.save(update_fields=["status", "updated_at"])

    try:
        time.sleep(1)
        synthetic_token_count = len(record.message.split())
        record.status = ProcessingTask.Status.COMPLETED
        record.result_summary = (
            f"Simulated verification complete for {record.email} "
            f"({synthetic_token_count} words, processed at {timezone.now().isoformat()})"
        )
        record.save(update_fields=["status", "result_summary", "updated_at"])
        return {"task_id": str(record.task_id), "status": record.status}
    except Exception as exc:
        record.status = ProcessingTask.Status.FAILED
        record.result_summary = "Processing failed during simulated step."
        record.save(update_fields=["status", "result_summary", "updated_at"])
        raise self.retry(exc=exc)
