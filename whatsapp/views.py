"""
WhatsApp Cloud API webhook.

Meta calls GET once to verify the URL, then POSTs every incoming message.
Set the callback URL in the Meta developer dashboard to https://<your-domain>/whatsapp/webhook/
"""
import hashlib
import hmac
import json
import logging

from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from core.services.inbound import handle_incoming

logger = logging.getLogger(__name__)


def _valid_signature(request) -> bool:
    if not settings.WHATSAPP_APP_SECRET:
        return settings.DEBUG  # allow unsigned requests only in local development
    header = request.headers.get("X-Hub-Signature-256", "")
    expected = "sha256=" + hmac.new(settings.WHATSAPP_APP_SECRET.encode(), request.body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header, expected)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def webhook(request):
    if request.method == "GET":
        if (request.GET.get("hub.mode") == "subscribe"
                and request.GET.get("hub.verify_token") == settings.WHATSAPP_VERIFY_TOKEN):
            return HttpResponse(request.GET.get("hub.challenge", ""))
        return HttpResponseForbidden("Verification failed")

    if not _valid_signature(request):
        return HttpResponseForbidden("Bad signature")
    try:
        payload = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return HttpResponse(status=400)

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            names = {c.get("wa_id"): c.get("profile", {}).get("name", "") for c in value.get("contacts", [])}
            for message in value.get("messages", []):  # status updates have no "messages"
                try:
                    handle_incoming(message, contact_name=names.get(message.get("from"), ""))
                except Exception:
                    logger.exception("Failed to handle message %s", message.get("id"))
    # Always 200 quickly, otherwise Meta keeps retrying.
    return HttpResponse("ok")
