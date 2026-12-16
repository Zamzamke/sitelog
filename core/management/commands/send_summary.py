"""Build (and optionally send) the daily summary now: python manage.py send_summary [--date 2026-12-16] [--send]"""
from datetime import date

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Company
from core.services.summaries import create_summary, send_summary


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--date")
        parser.add_argument("--send", action="store_true", help="Send to the owner's WhatsApp")

    def handle(self, *args, **o):
        day = date.fromisoformat(o["date"]) if o["date"] else timezone.localdate()
        for company in Company.objects.all():
            summary = create_summary(company, day, regenerate=True)
            if o["send"]:
                send_summary(summary)
            self.stdout.write(summary.text + "\n")
