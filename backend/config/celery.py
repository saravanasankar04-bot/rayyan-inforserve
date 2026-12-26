import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("rayyan_inforserve")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "daily-ai-audit": {
        "task": "apps.ai_intel.tasks.run_scheduled_ai_audit",
        "schedule": crontab(hour=2, minute=0),
    },
    "weekly-ai-business-report": {
        "task": "apps.ai_intel.tasks.generate_scheduled_ai_report",
        "schedule": crontab(day_of_week="monday", hour=6, minute=0),
    },
    "hourly-overdue-task-check": {
        "task": "apps.tasks.tasks.flag_overdue_tasks",
        "schedule": crontab(minute=0),
    },
}
