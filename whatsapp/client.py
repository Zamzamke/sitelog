"""
WhatsApp Cloud API (Meta) client: download media, send messages.

Note on WhatsApp's 24-hour rule: you can reply freely within 24h of the user's
last message. Messages you start (e.g. the 6pm summary to an owner who hasn't
written today) must use a pre-approved message template. `send_summary` handles
this by using WHATSAPP_SUMMARY_TEMPLATE when it is configured.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com"
TIMEOUT = 30


class WhatsAppError(Exception):
    pass


def _headers():
    return {"Authorization": f"Bearer {settings.WHATSAPP_TOKEN}"}


def _url(path: str) -> str:
    return f"{GRAPH}/{settings.WHATSAPP_API_VERSION}/{path}"


def download_media(media_id: str) -> tuple[bytes, str]:
    """Returns (bytes, mime_type) for a media id received in a webhook."""
    meta = requests.get(_url(media_id), headers=_headers(), timeout=TIMEOUT)
    if meta.status_code != 200:
        raise WhatsAppError(f"Media lookup failed: {meta.status_code} {meta.text[:200]}")
    info = meta.json()
    file_resp = requests.get(info["url"], headers=_headers(), timeout=TIMEOUT)
    if file_resp.status_code != 200:
        raise WhatsAppError(f"Media download failed: {file_resp.status_code}")
    return file_resp.content, info.get("mime_type", "application/octet-stream")


def _post_message(payload: dict) -> dict:
    if not settings.WHATSAPP_SEND_ENABLED:
        logger.info("[WhatsApp send disabled] %s", payload)
        return {"dry_run": True, "payload": payload}
    resp = requests.post(
        _url(f"{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"), headers=_headers(), json=payload, timeout=TIMEOUT
    )
    if resp.status_code >= 300:
        raise WhatsAppError(f"Send failed: {resp.status_code} {resp.text[:300]}")
    return resp.json()


def send_text(to: str, body: str) -> dict:
    # WhatsApp limits a text body to 4096 characters.
    return _post_message(
        {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body[:4096], "preview_url": False}}
    )


def send_template(to: str, template: str, params: list[str]) -> dict:
    return _post_message(
        {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template,
                "language": {"code": settings.WHATSAPP_TEMPLATE_LANGUAGE},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}],
            },
        }
    )


def send_summary(to: str, company_name: str, day_label: str, body: str) -> dict:
    """Send a business-initiated summary, through a template when one is configured.

    The template should have 3 body variables, e.g.
    "Daily site report for {{1}} – {{2}}:\\n\\n{{3}}"
    Template variables can't contain newlines or long runs of spaces, so the body is flattened.
    """
    if settings.WHATSAPP_SUMMARY_TEMPLATE:
        flat = " | ".join(line.strip() for line in body.splitlines() if line.strip())
        return send_template(to, settings.WHATSAPP_SUMMARY_TEMPLATE, [company_name, day_label, flat[:1000]])
    return send_text(to, body)
