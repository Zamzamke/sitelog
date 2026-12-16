"""
Send a fake WhatsApp message through the full pipeline, without WhatsApp.

  python manage.py simulate_report --phone 254700000002 --text "Leo tumemaliza walling first floor, tumetumia bags 45 za simiti"
  python manage.py simulate_report --phone 254700000002 --audio voice.ogg
  python manage.py simulate_report --phone 254700000002 --image site.jpg --caption "first floor"
  python manage.py simulate_report --phone 254700000001 --text "How much cement has Kitengela used?"   # owner question
"""
import json
import uuid
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from core.models import Report, Worker, normalize_phone
from core.services import inbound
from core.services.processing import process_report


class Command(BaseCommand):
    help = "Simulate an incoming WhatsApp message (text, voice note or photo)"

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True)
        g = parser.add_mutually_exclusive_group(required=True)
        g.add_argument("--text")
        g.add_argument("--audio", help="Path to an audio file (ogg/mp3/m4a)")
        g.add_argument("--image", help="Path to a photo (jpg/png)")
        parser.add_argument("--caption", default="")

    def handle(self, *args, **o):
        phone = normalize_phone(o["phone"])
        if o["text"]:
            report = inbound.handle_incoming({"from": phone, "id": f"sim-{uuid.uuid4()}", "type": "text",
                                              "text": {"body": o["text"]}})
            if report is None:
                self.stdout.write("Handled as an owner message / unregistered number (see the log above for the reply).")
                return
            report.refresh_from_db()
        else:
            worker = Worker.objects.filter(phone=phone).first()
            if not worker:
                raise CommandError(f"No worker with phone {phone}. Run seed_demo or add one in the admin.")
            path = Path(o["audio"] or o["image"])
            if not path.exists():
                raise CommandError(f"File not found: {path}")
            report = Report.objects.create(
                worker=worker, company=worker.company, site=worker.default_site,
                kind=Report.Kind.AUDIO if o["audio"] else Report.Kind.IMAGE, raw_text=o["caption"])
            report.media_file.save(f"sim-{report.pk}{path.suffix.lower()}", ContentFile(path.read_bytes()))
            report = process_report(report.pk)

        self.stdout.write(self.style.SUCCESS(f"\nReport #{report.pk}: {report.status}  site={report.site}"))
        if report.transcript:
            self.stdout.write(f"Transcript: {report.transcript}")
        if report.image_description:
            self.stdout.write(f"Photo: {report.image_description}")
        if report.error:
            self.stdout.write(self.style.WARNING(f"Note: {report.error}"))
        self.stdout.write(json.dumps(report.extracted, indent=2, ensure_ascii=False))
