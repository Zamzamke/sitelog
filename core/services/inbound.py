"""
Routes an incoming WhatsApp message:
- from a registered worker  -> becomes a Report and is processed by the AI
- from a company owner      -> a question ("how much cement this week?") or a command
- from anyone else          -> polite "not registered" reply
"""
import logging

from django.utils import timezone

from ai.llm import LLMError
from whatsapp import client as wa

from ..models import Company, Report, Worker, normalize_phone

logger = logging.getLogger(__name__)

OWNER_HELP = (
    "Hi! Ask me anything about your sites, e.g.\n"
    "• How much cement did we use this week?\n"
    "• Which site is behind schedule?\n"
    "• Any safety issues today?\n"
    "Or send *summary* for today's report so far."
)


def handle_incoming(message: dict, contact_name: str = "") -> Report | None:
    """`message` is one item from the WhatsApp webhook `messages` array."""
    phone = normalize_phone(message.get("from", ""))
    msg_type = message.get("type")
    msg_id = message.get("id")

    if msg_id and Report.objects.filter(wa_message_id=msg_id).exists():
        return None  # WhatsApp retries webhooks; ignore duplicates

    worker = Worker.objects.filter(phone=phone, is_active=True).select_related("company", "default_site").first()
    owner_company = Company.objects.filter(owner_phone=phone).first() if not worker else None

    if owner_company:
        _handle_owner(owner_company, phone, message)
        return None
    if not worker:
        _reply(phone, "Samahani, namba hii haijasajiliwa. / Sorry, this number isn't registered. Please contact your site manager.")
        return None

    report = Report(
        worker=worker, company=worker.company, site=worker.default_site,
        wa_message_id=msg_id, received_at=timezone.now(), report_date=timezone.localdate(),
    )
    if msg_type == "text":
        report.kind = Report.Kind.TEXT
        report.raw_text = message.get("text", {}).get("body", "")
    elif msg_type in ("audio", "voice"):
        report.kind = Report.Kind.AUDIO
        report.wa_media_id = message.get(msg_type, {}).get("id", "")
    elif msg_type == "image":
        report.kind = Report.Kind.IMAGE
        report.wa_media_id = message["image"].get("id", "")
        report.raw_text = message["image"].get("caption", "")
    else:
        _reply(phone, "Tuma text, voice note au picha tu. / Please send text, a voice note or a photo.")
        return None
    report.save()

    from ..tasks import process_report_task  # avoid circular import

    process_report_task.delay(report.pk)
    return report


def _handle_owner(company: Company, phone: str, message: dict):
    if message.get("type") != "text":
        _reply(phone, OWNER_HELP)
        return
    text = message.get("text", {}).get("body", "").strip()
    lowered = text.lower()
    if lowered in ("hi", "hello", "help", "habari", "menu"):
        _reply(phone, OWNER_HELP)
        return
    if lowered in ("summary", "report", "ripoti"):
        from .summaries import create_summary

        summary = create_summary(company, timezone.localdate(), regenerate=True)
        _reply(phone, summary.text)
        return
    from .qa import answer_question

    try:
        _reply(phone, answer_question(company, text))
    except LLMError:
        logger.exception("Owner question failed")
        _reply(phone, "Sorry, I couldn't answer that right now. Please try again in a minute.")


def _reply(phone: str, body: str):
    try:
        wa.send_text(phone, body)
    except wa.WhatsAppError:
        logger.exception("Reply to %s failed", phone)
