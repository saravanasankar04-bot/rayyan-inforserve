from celery import shared_task
from django.utils import timezone
from .models import Task


@shared_task
def flag_overdue_tasks():
    now = timezone.now()
    due_reminders = Task.objects.filter(
        reminder_at__lte=now, reminder_sent=False, status__in=["pending", "in_progress"]
    )
    count = due_reminders.update(reminder_sent=True)
    overdue_count = Task.objects.filter(
        due_at__lt=now, status__in=["pending", "in_progress"]
    ).count()
    return {"reminders_dispatched": count, "overdue_tasks": overdue_count}
