"""Background jobs (Celery). Run inline when CELERY_TASK_ALWAYS_EAGER=true."""
import logging

from celery import shared_task
from django.utils import timezone

from .models import Company, DailySummary

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def process_report_task(self, report_id: int):
    from .services.processing import process_report

    report = process_report(report_id)
    return report.status


@shared_task
def send_due_daily_summaries():
    """Runs every 15 min; sends each company's summary once its summary_time has passed."""
    from .services.summaries import create_summary, send_summary

    now = timezone.localtime()
    sent = 0
    for company in Company.objects.all():
        if now.time() < company.summary_time:
            continue
        if DailySummary.objects.filter(company=company, date=now.date(), sent_at__isnull=False).exists():
            continue
        try:
            # Without an owner phone nothing is sent, so build the summary once instead of on every run.
            send_summary(create_summary(company, now.date(), regenerate=bool(company.owner_phone)))
            sent += 1
        except Exception:
            logger.exception("Daily summary failed for %s", company)
    return sent


@shared_task
def check_missing_reports():
    from .services.alerts import check_missing_reports as check

    return sum(len(check(c)) for c in Company.objects.all())


@shared_task
def check_schedules():
    from .services.alerts import check_schedule

    return sum(len(check_schedule(c)) for c in Company.objects.all())
