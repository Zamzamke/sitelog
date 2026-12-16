"""
"Ask your sites": answers an owner's plain-language question from the data.

Prototype approach: gather a compact snapshot of recent data and give it to the
model. Fine for a handful of sites; for large companies switch to letting the
model call query tools (or generate read-only SQL) instead.
"""
from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from ai.llm import get_llm, to_json

from ..models import Attendance, Company, Issue, MaterialBudget, MaterialUsage, TaskProgress
from .alerts import material_used_total

QA_SYSTEM = """You are the assistant for a construction company owner in Kenya. Answer the question using ONLY
the data provided. If the data does not contain the answer, say so plainly and suggest what to ask the site to report.
Be concise (this is read on WhatsApp), give numbers with units and dates, and name the site.
Reply in the language the owner used."""


def build_snapshot(company: Company, days: int = 30) -> dict:
    since = timezone.localdate() - timedelta(days=days)
    sites = []
    for site in company.sites.all().order_by("name"):
        budgets = [
            {"material": b.material.name, "unit": b.material.unit, "planned": float(b.planned_quantity),
             "used_to_date": float(material_used_total(site, b.material))}
            for b in MaterialBudget.objects.filter(site=site).select_related("material")
        ]
        usage = (MaterialUsage.objects.filter(site=site, date__gte=since)
                 .values("date", "material_name", "unit", "kind").annotate(qty=Sum("quantity")).order_by("date"))
        sites.append({
            "site": site.name,
            "status": site.status,
            "location": site.location,
            "planned_end": site.planned_end_date,
            "progress_percent": site.progress_percent,
            "stages": [{"name": s.name, "percent": s.percent_complete, "planned_end": s.planned_end,
                        "behind": s.is_behind} for s in site.stages.all()],
            "material_budgets": budgets,
            "material_log": [{**u, "qty": float(u["qty"])} for u in usage],
            "work_log": list(TaskProgress.objects.filter(site=site, date__gte=since)
                             .values("date", "description", "status").order_by("date")),
            "attendance": list(Attendance.objects.filter(site=site, date__gte=since)
                               .values("date", "workers_present", "workers_absent").order_by("date")),
            "issues": list(Issue.objects.filter(site=site, date__gte=since)
                           .values("date", "category", "severity", "description", "resolved").order_by("date")),
        })
    return {"today": timezone.localdate(), "period_days": days, "sites": sites}


def answer_question(company: Company, question: str, days: int = 30) -> str:
    snapshot = build_snapshot(company, days)
    return get_llm().text(system=QA_SYSTEM, content=f"Data:\n{to_json(snapshot)}\n\nQuestion: {question}", max_tokens=800)
