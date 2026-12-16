"""
Rules that turn site data into alerts for the owner. Each alert has a
dedupe_key so the same problem is only sent once.
"""
import hashlib
import logging
from datetime import date, datetime

from django.db import IntegrityError
from django.db.models import Sum
from django.utils import timezone

from whatsapp import client as wa

from ..models import Alert, Company, Issue, MaterialBudget, MaterialUsage, Report, Stage

logger = logging.getLogger(__name__)

OVERUSE_LEVELS = (100, 90)  # percent of budget


def raise_alert(company: Company, kind: str, message: str, dedupe_key: str, site=None, send=True):
    """Create the alert if it is new, and send it to the owner. Returns the Alert or None if duplicate."""
    if Alert.objects.filter(dedupe_key=dedupe_key).exists():
        return None
    try:
        alert = Alert.objects.create(company=company, site=site, kind=kind, message=message, dedupe_key=dedupe_key)
    except IntegrityError:  # raced with another worker
        return None
    if send and company.owner_phone:
        try:
            wa.send_text(company.owner_phone, f"⚠️ {message}")
            alert.sent_at = timezone.now()
            alert.save(update_fields=["sent_at"])
        except wa.WhatsAppError:
            logger.exception("Could not send alert %s", alert.pk)
    return alert


def check_report_alerts(report: Report):
    site, company = report.site, report.company
    for issue in report.issues.all():
        # Keyed on report + content (not issue id) so re-processing a report doesn't re-alert.
        fingerprint = hashlib.sha1(f"{issue.category}|{issue.description.strip().lower()}".encode()).hexdigest()[:16]
        if issue.category == Issue.Category.SAFETY:
            raise_alert(company, Alert.Kind.SAFETY, f"Safety concern at {site.name}: {issue.description}",
                        f"safety:{report.pk}:{fingerprint}", site)
        elif issue.severity == Issue.Severity.HIGH:
            raise_alert(company, Alert.Kind.HIGH_SEVERITY_ISSUE,
                        f"{issue.get_category_display()} at {site.name}: {issue.description}",
                        f"issue:{report.pk}:{fingerprint}", site)

    used_materials = {m.material_id for m in report.materials.all() if m.material_id and m.kind == MaterialUsage.Kind.USED}
    for budget in MaterialBudget.objects.filter(site=site, material_id__in=used_materials).select_related("material"):
        check_material_budget(budget)


def material_used_total(site, material):
    total = MaterialUsage.objects.filter(site=site, material=material, kind=MaterialUsage.Kind.USED).aggregate(
        t=Sum("quantity"))["t"]
    return total or 0


def check_material_budget(budget: MaterialBudget):
    if not budget.planned_quantity:
        return None
    used = material_used_total(budget.site, budget.material)
    pct = float(used) / float(budget.planned_quantity) * 100
    progress = budget.site.progress_percent
    for level in OVERUSE_LEVELS:
        if pct >= level:
            unit = budget.material.unit
            msg = (f"{budget.site.name} has used {float(used):g} of {float(budget.planned_quantity):g} {unit} of "
                   f"{budget.material.name} budgeted ({pct:.0f}%), while the project is about {progress}% complete.")
            # At 90% only warn if usage is running ahead of progress.
            if level == 100 or pct > progress + 15:
                return raise_alert(budget.site.company, Alert.Kind.MATERIAL_OVERUSE, msg,
                                   f"overuse:{budget.site_id}:{budget.material_id}:{level}", budget.site)
            return None
    return None


def check_missing_reports(company: Company, day: date | None = None, now: datetime | None = None):
    """After the cutoff time, alert for active sites with no report today."""
    now = timezone.localtime(now or timezone.now())
    day = day or now.date()
    if day == now.date() and now.time() < company.report_cutoff_time:
        return []
    raised = []
    for site in company.sites.filter(status="active"):
        if not Report.objects.filter(site=site, report_date=day).exists():
            alert = raise_alert(company, Alert.Kind.MISSING_REPORT,
                                f"No report received from {site.name} for {day:%a %d %b}.",
                                f"missing:{site.pk}:{day.isoformat()}", site)
            if alert:
                raised.append(alert)
    return raised


def check_schedule(company: Company, today: date | None = None):
    today = today or timezone.localdate()
    raised = []
    for stage in Stage.objects.filter(site__company=company, site__status="active", planned_end__lt=today,
                                      percent_complete__lt=100).select_related("site"):
        days_late = (today - stage.planned_end).days
        week = today.isocalendar().week  # re-alert at most weekly
        alert = raise_alert(company, Alert.Kind.BEHIND_SCHEDULE,
                            f"{stage.site.name}: '{stage.name}' was due {stage.planned_end:%d %b} "
                            f"({days_late} days ago) and is {stage.percent_complete}% done.",
                            f"behind:{stage.pk}:{today.year}-{week}", stage.site)
        if alert:
            raised.append(alert)
    return raised
