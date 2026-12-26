from celery import shared_task
from .engine import generate_ai_business_report, run_ai_audit


@shared_task
def run_scheduled_ai_audit():
    return run_ai_audit()


@shared_task
def generate_scheduled_ai_report():
    report = generate_ai_business_report(report_type="weekly")
    return {"report_id": str(report.id), "period_label": report.period_label}
