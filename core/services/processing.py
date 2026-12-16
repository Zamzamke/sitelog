"""
The AI pipeline for one field report:
media -> transcript/photo description -> structured extraction -> database
records -> alerts -> confirmation reply to the worker.
"""
import logging
from datetime import date
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction

from ai import extraction, transcription
from ai.llm import LLMError
from whatsapp import client as wa

from ..models import Attendance, Issue, MaterialUsage, Report, Stage, TaskProgress
from . import alerts
from .matching import best_match

logger = logging.getLogger(__name__)

EXT_BY_MIME = {"audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _fetch_media(report: Report) -> tuple[bytes, str]:
    if report.media_file:
        report.media_file.open("rb")
        data = report.media_file.read()
        report.media_file.close()
        ext = report.media_file.name.rsplit(".", 1)[-1].lower()
        mime = next((m for m, e in EXT_BY_MIME.items() if e == ext), "application/octet-stream")
        return data, mime
    data, mime = wa.download_media(report.wa_media_id)
    ext = EXT_BY_MIME.get(mime.split(";")[0].strip(), "bin")
    report.media_file.save(f"{report.pk}.{ext}", ContentFile(data), save=False)
    return data, mime.split(";")[0].strip()


def _to_decimal(value):
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _parse_date(value, fallback: date) -> date:
    if not value:
        return fallback
    try:
        parsed = date.fromisoformat(str(value)[:10])
    except ValueError:
        return fallback
    # Guard against hallucinated dates: only accept the last 7 days.
    if parsed > fallback or (fallback - parsed).days > 7:
        return fallback
    return parsed


def _context_for(report: Report, site) -> str:
    company = report.company
    stages = list(site.stages.values_list("name", flat=True)) if site else []
    return extraction.build_context(
        today=report.report_date,
        sites=[s.name for s in company.sites.filter(status="active")],
        materials=[f"{m.name} ({m.unit})" for m in company.materials.all()],
        stages=stages,
    )


def process_report(report_id: int, notify_worker: bool = True) -> Report:
    report = Report.objects.select_related("worker", "company", "site").get(pk=report_id)
    try:
        # 1. Turn media into text
        if report.kind == Report.Kind.AUDIO and not report.transcript:
            data, _ = _fetch_media(report)
            report.transcript = transcription.transcribe(data, filename=report.media_file.name or "voice.ogg")
        elif report.kind == Report.Kind.IMAGE and not report.image_description:
            data, mime = _fetch_media(report)
            report.image_description = extraction.describe_photo(data, mime, report.raw_text)

        text = report.content_for_ai
        if not text.strip():
            raise LLMError("Report has no usable content")

        # 2. Extract structured data
        guess_site = report.site or (report.worker.default_site if report.worker else None)
        result = extraction.extract_report(text=text, context=_context_for(report, guess_site))
        report.extracted = result
        report.ai_summary = (result.get("summary") or "")[:500]

        site = best_match(result.get("site_name"), report.company.sites.all(), lambda s: s.all_names()) or guess_site
        report.site = site
        report.report_date = _parse_date(result.get("report_date"), report.report_date)

        confident = float(result.get("confidence") or 0) >= settings.AI_REVIEW_CONFIDENCE_THRESHOLD
        report.status = Report.Status.PROCESSED if (site and confident) else Report.Status.NEEDS_REVIEW
        report.error = "" if site else "Could not tell which site this report is about"

        # 3. Save records (re-processing a report replaces its old records)
        with transaction.atomic():
            report.save()
            if site:
                _save_records(report, site, result)

        # 4. Alerts, then confirm to the worker
        if site:
            alerts.check_report_alerts(report)
        if notify_worker and report.worker:
            reply = result.get("reply_to_worker") or "Asante, report imepokelewa."
            if not site:
                reply += "\n\nTafadhali taja site / Please say which site this is for."
            _safe_send(report.worker.phone, reply)

    except (LLMError, wa.WhatsAppError) as exc:
        logger.exception("Processing report %s failed", report_id)
        report.status = Report.Status.FAILED
        report.error = str(exc)[:2000]
        report.save()
        if notify_worker and report.worker:
            _safe_send(report.worker.phone, "Samahani, report haikusomeka vizuri. Tafadhali tuma tena. / Sorry, we couldn't read that report, please resend.")
    return report


def _save_records(report: Report, site, result: dict):
    day = report.report_date
    for rel in (report.tasks, report.materials, report.attendance, report.issues):
        rel.all().delete()

    stages = list(site.stages.all())
    for t in result.get("tasks") or []:
        stage = best_match(t.get("stage"), stages, lambda s: [s.name.lower()])
        pct = t.get("stage_percent_complete")
        pct = max(0, min(100, int(pct))) if isinstance(pct, (int, float)) else None
        TaskProgress.objects.create(
            report=report, site=site, stage=stage, date=day,
            description=(t.get("description") or "")[:500],
            status=t.get("status") if t.get("status") in TaskProgress.Status.values else TaskProgress.Status.IN_PROGRESS,
            percent_complete=pct,
        )
        if stage:
            new_pct = 100 if t.get("status") == "done" and pct is None and _sounds_like_whole_stage(t, stage) else pct
            if new_pct is not None and new_pct > stage.percent_complete:
                Stage.objects.filter(pk=stage.pk).update(percent_complete=new_pct)

    materials = list(report.company.materials.all())
    for m in result.get("materials") or []:
        qty = _to_decimal(m.get("quantity"))
        if qty is None or qty < 0:
            continue
        mat = best_match(m.get("name"), materials, lambda x: x.all_names())
        MaterialUsage.objects.create(
            report=report, site=site, material=mat, date=day,
            material_name=(m.get("name") or "")[:100], quantity=qty,
            unit=(m.get("unit") or (mat.unit if mat else ""))[:30],
            kind=m.get("kind") if m.get("kind") in MaterialUsage.Kind.values else MaterialUsage.Kind.USED,
        )

    att = result.get("attendance") or {}
    if att.get("workers_present") is not None or att.get("workers_absent") is not None:
        Attendance.objects.create(
            report=report, site=site, date=day,
            workers_present=att.get("workers_present"), workers_absent=att.get("workers_absent"),
            notes=(att.get("notes") or "")[:500],
        )

    for i in result.get("issues") or []:
        Issue.objects.create(
            report=report, site=site, date=day,
            category=i.get("category") if i.get("category") in Issue.Category.values else Issue.Category.OTHER,
            severity=i.get("severity") if i.get("severity") in Issue.Severity.values else Issue.Severity.MEDIUM,
            description=i.get("description") or "",
        )


def _sounds_like_whole_stage(task: dict, stage) -> bool:
    """'Slab done' completes the slab stage; 'finished 2 columns' does not."""
    desc = (task.get("description") or "").lower()
    return stage.name.lower() in desc and any(w in desc for w in ("complete", "completed", "finished", "done"))


def _safe_send(phone: str, body: str):
    try:
        wa.send_text(phone, body)
    except wa.WhatsAppError:
        logger.exception("Could not send WhatsApp message to %s", phone)
