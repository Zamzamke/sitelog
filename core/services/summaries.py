"""
Daily summaries for the owner. Numbers always come from the database; the
AI is only (optionally) used to polish wording, never to compute totals.
"""
import logging
from collections import defaultdict
from datetime import date

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from ai.llm import LLMError, get_llm, to_json
from whatsapp import client as wa

from ..models import Attendance, Company, DailySummary, Issue, MaterialUsage, Report, TaskProgress

logger = logging.getLogger(__name__)


def build_summary_data(company: Company, day: date) -> dict:
    sites = []
    for site in company.sites.filter(status="active").order_by("name"):
        reports = Report.objects.filter(site=site, report_date=day)
        tasks = TaskProgress.objects.filter(site=site, date=day)
        att = Attendance.objects.filter(site=site, date=day).aggregate(p=Sum("workers_present"), a=Sum("workers_absent"))
        mats = defaultdict(lambda: {"used": 0, "received": 0, "unit": ""})
        for mu in MaterialUsage.objects.filter(site=site, date=day).select_related("material"):
            key = mu.material.name if mu.material else mu.material_name
            mats[key][mu.kind] += float(mu.quantity)
            mats[key]["unit"] = mu.unit or (mu.material.unit if mu.material else "")
        issues_today = Issue.objects.filter(site=site, date=day)
        open_older = Issue.objects.filter(site=site, resolved=False, date__lt=day).count()
        sites.append({
            "site": site.name,
            "reports": reports.count(),
            "needs_review": reports.filter(status=Report.Status.NEEDS_REVIEW).count(),
            "progress_percent": site.progress_percent,
            "behind_stages": [s.name for s in site.stages.all() if s.is_behind],
            "tasks": [{"description": t.description, "status": t.status} for t in tasks],
            "workers_present": att["p"],
            "workers_absent": att["a"],
            "materials": dict(mats),
            "issues": [{"category": i.category, "severity": i.severity, "description": i.description} for i in issues_today],
            "older_open_issues": open_older,
        })
    return {"company": company.name, "date": day.isoformat(), "sites": sites}


def _fmt_qty(q):
    return f"{q:g}"


def render_summary_text(data: dict) -> str:
    day = date.fromisoformat(data["date"])
    lines = [f"📋 *{data['company']} – site report {day:%a %d %b %Y}*"]
    missing = []
    for s in data["sites"]:
        if not s["reports"]:
            missing.append(s["site"])
            continue
        lines.append("")
        lines.append(f"🏗️ *{s['site']}* — {s['progress_percent']}% overall")
        for t in s["tasks"]:
            icon = {"done": "✅", "blocked": "⛔"}.get(t["status"], "🔨")
            lines.append(f"{icon} {t['description']}")
        if s["workers_present"] is not None or s["workers_absent"]:
            absent = f", {s['workers_absent']} absent" if s["workers_absent"] else ""
            lines.append(f"👷 {s['workers_present'] or 0} on site{absent}")
        for name, m in s["materials"].items():
            parts = []
            if m["used"]:
                parts.append(f"used {_fmt_qty(m['used'])}")
            if m["received"]:
                parts.append(f"received {_fmt_qty(m['received'])}")
            lines.append(f"🧱 {name}: {', '.join(parts)} {m['unit']}".rstrip())
        for i in s["issues"]:
            icon = "🔴" if i["severity"] == "high" or i["category"] == "safety" else "🟠"
            lines.append(f"{icon} {i['description']}")
        if s["behind_stages"]:
            lines.append(f"⏰ Behind schedule: {', '.join(s['behind_stages'])}")
        if s["older_open_issues"]:
            lines.append(f"📌 {s['older_open_issues']} earlier issue(s) still open")
        if s["needs_review"]:
            lines.append(f"🔎 {s['needs_review']} report(s) need a quick check in the dashboard")
    if missing:
        lines.append("")
        lines.append(f"❗ No report from: {', '.join(missing)}")
    if all(not s["reports"] for s in data["sites"]):
        lines.append("")
        lines.append("No site reports were received today.")
    return "\n".join(lines)


POLISH_SYSTEM = """You rewrite a construction company's daily site summary for the owner to read on WhatsApp.
Keep every number, site name and issue exactly as given. Do not add facts. Lead with the most important
problem if there is one. Keep the emoji line format and keep it short."""


def polish(text: str, data: dict) -> str:
    try:
        return get_llm().text(system=POLISH_SYSTEM, content=f"Data:\n{to_json(data)}\n\nDraft:\n{text}", max_tokens=1200)
    except LLMError:
        logger.warning("Summary polish failed; sending the plain version")
        return text


def create_summary(company: Company, day: date, regenerate: bool = False) -> DailySummary:
    existing = DailySummary.objects.filter(company=company, date=day).first()
    if existing and not regenerate:
        return existing
    data = build_summary_data(company, day)
    text = render_summary_text(data)
    if settings.AI_POLISH_SUMMARIES:
        text = polish(text, data)
    summary, _ = DailySummary.objects.update_or_create(company=company, date=day, defaults={"text": text, "data": data})
    return summary


def send_summary(summary: DailySummary):
    company = summary.company
    if not company.owner_phone:
        return summary
    wa.send_summary(company.owner_phone, company.name, f"{summary.date:%a %d %b}", summary.text)
    summary.sent_at = timezone.now()
    summary.save(update_fields=["sent_at"])
    return summary
