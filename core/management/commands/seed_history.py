"""
Fills the demo company with two weeks of realistic site reports, so the dashboard
has something to show (for demos to prospective clients, or frontend work)
without spending on AI calls. Run after seed_demo:

    python manage.py seed_history [--days 14]
"""
import io
import random
from datetime import datetime, time, timedelta

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from core.models import (Alert, Attendance, Company, Issue, MaterialUsage, Report, Stage, TaskProgress)
from core.services import alerts
from core.services.summaries import create_summary

WORK = {
    "Kitengela Apartments": [
        ("Blockwork on first floor, east wing", "First floor walling"),
        ("Blockwork on first floor, west wing", "First floor walling"),
        ("Fixing lintel reinforcement over windows", "First floor walling"),
        ("Casting ring beam, east side", "First floor walling"),
        ("Plumbing sleeves placed in walls", None),
    ],
    "Ruiru Maisonettes": [
        ("Foundation walling, north side", "Foundation"),
        ("Foundation walling, south side", "Foundation"),
        ("Backfilling and compaction", "Foundation"),
        ("Hardcore and murram blinding", "Foundation"),
    ],
    "Syokimau Warehouse": [
        ("Clearing bushes and topsoil", "Site clearing"),
        ("Setting out building lines", "Site clearing"),
        ("Demolishing old perimeter wall", "Site clearing"),
    ],
}
MATERIALS = {
    "Kitengela Apartments": [("Cement", 30, 55, "bags"), ("Machine-cut stones", 250, 500, "pieces"), ("Sand", 2, 6, "tonnes"),
                             ("Steel bars", 10, 40, "pieces")],
    "Ruiru Maisonettes": [("Cement", 12, 30, "bags"), ("Machine-cut stones", 150, 400, "pieces"), ("Ballast", 1, 4, "tonnes")],
    "Syokimau Warehouse": [],
}
ISSUES = [
    ("equipment", "high", "Concrete mixer broke down, work stopped for 3 hours"),
    ("weather", "medium", "Heavy rain from 2pm, walling stopped"),
    ("material_shortage", "medium", "Ran out of sand by midday, delivery expected tomorrow"),
    ("labour", "low", "Three casual workers did not report"),
    ("safety", "high", "Two workers on scaffolding without helmets"),
    ("quality", "medium", "Some blocks delivered are chipped, about 40 rejected"),
]


def placeholder_photo(seed: int) -> bytes | None:
    """A simple generated 'site photo' so photo reports render in the dashboard."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    rnd = random.Random(seed)
    img = Image.new("RGB", (640, 480), (150 + rnd.randint(0, 40), 170, 190))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 330, 640, 480], fill=(140, 120, 95))
    for i in range(rnd.randint(4, 7)):  # courses of blockwork
        y = 320 - i * 34
        for x in range(60 + (i % 2) * 30, 560, 62):
            d.rectangle([x, y - 30, x + 58, y], fill=(200, 195, 180), outline=(120, 115, 105))
    for x in (40, 600):  # scaffolding poles
        d.line([x, 60, x, 340], fill=(90, 90, 90), width=6)
    d.line([40, 150, 600, 150], fill=(90, 90, 90), width=4)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue()


class Command(BaseCommand):
    help = "Create two weeks of demo reports for the demo company (no AI calls)"

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14)

    def handle(self, *args, **o):
        company = Company.objects.filter(name="Baraka Builders Ltd").first()
        if not company:
            raise CommandError("Run `python manage.py seed_demo` first.")
        rnd = random.Random(42)
        Report.objects.filter(company=company).delete()
        Alert.objects.filter(company=company).delete()
        Issue.objects.filter(site__company=company).delete()
        company.summaries.all().delete()

        today = timezone.localdate()
        tz = timezone.get_current_timezone()
        materials = {m.name: m for m in company.materials.all()}
        workers = {w.default_site_id: w for w in company.workers.all()}
        count = 0
        for site in company.sites.all():
            worker = workers.get(site.pk)
            stages = {s.name: s for s in site.stages.all()}
            for back in range(o["days"], -1, -1):
                day = today - timedelta(days=back)
                if day.weekday() == 6:  # no work on Sundays
                    continue
                if back == 0 and site.name == "Syokimau Warehouse":
                    continue  # today's missing report, to show the alert
                if back > 0 and rnd.random() < 0.08:
                    continue
                received = timezone.make_aware(datetime.combine(day, time(17, rnd.randint(0, 50))), tz)
                kind = rnd.choice([Report.Kind.AUDIO, Report.Kind.AUDIO, Report.Kind.TEXT])
                work = rnd.sample(WORK[site.name], k=min(2, len(WORK[site.name])))
                present, absent = rnd.randint(8, 16), rnd.choice([0, 0, 1, 2, 3])
                mats = [(n, rnd.randint(lo, hi), u) for i, (n, lo, hi, u) in enumerate(MATERIALS[site.name]) if i == 0 or rnd.random() < 0.7]
                issue = rnd.choice(ISSUES) if rnd.random() < 0.3 else None
                if back == 0 and site.name == "Kitengela Apartments":
                    issue = ISSUES[0]

                said = "Leo tumefanya " + " na ".join(w[0].lower() for w in work) + ". "
                said += " ".join(f"Tumetumia {q} {u} za {n.lower()}." for n, q, u in mats)
                said += f" Watu {present} walikuja" + (f", {absent} hawakuja." if absent else ".")
                if issue:
                    said += f" Shida: {issue[2].lower()}."
                summary = f"{'; '.join(w[0] for w in work)}. {present} workers on site."
                status = Report.Status.NEEDS_REVIEW if (back in (0, 1) and site.name == "Ruiru Maisonettes") else Report.Status.PROCESSED
                if status == Report.Status.NEEDS_REVIEW:
                    said += " Pia simiti tumetumia kama 20 au 25 bags, sijui vizuri."

                report = Report.objects.create(
                    worker=worker, company=company, site=site, kind=kind, report_date=day, received_at=received,
                    raw_text=said if kind == Report.Kind.TEXT else "", transcript=said if kind == Report.Kind.AUDIO else "",
                    ai_summary=summary, status=status, extracted={"demo": True, "confidence": 0.9 if status == "processed" else 0.45},
                    error="" if status == "processed" else "AI unsure of cement quantity: '20 au 25 bags'",
                )
                for desc, stage_name in work:
                    TaskProgress.objects.create(report=report, site=site, date=day, description=desc,
                                                stage=stages.get(stage_name) if stage_name else None,
                                                status=rnd.choice(["in_progress", "in_progress", "done"]))
                for name, qty, unit in mats:
                    MaterialUsage.objects.create(report=report, site=site, material=materials[name], material_name=name,
                                                 date=day, quantity=qty, unit=unit)
                if rnd.random() < 0.2 and mats:
                    name, _, unit = mats[0]
                    MaterialUsage.objects.create(report=report, site=site, material=materials[name], material_name=name,
                                                 date=day, quantity=rnd.randint(50, 120), unit=unit, kind="received")
                Attendance.objects.create(report=report, site=site, date=day, workers_present=present, workers_absent=absent)
                if issue:
                    Issue.objects.create(report=report, site=site, date=day, category=issue[0], severity=issue[1],
                                         description=issue[2], resolved=back > 4 and rnd.random() < 0.7)
                count += 1

                if site.name != "Syokimau Warehouse" and rnd.random() < 0.35:
                    data = placeholder_photo(rnd.randint(0, 10_000))
                    if data:
                        photo = Report.objects.create(
                            worker=worker, company=company, site=site, kind=Report.Kind.IMAGE, report_date=day,
                            received_at=received + timedelta(minutes=2), raw_text=work[0][0], status=Report.Status.PROCESSED,
                            image_description=f"{work[0][0]}. Blockwork courses visible with scaffolding on both ends.",
                            ai_summary=f"Photo: {work[0][0].lower()}", extracted={"demo": True})
                        photo.media_file.save(f"demo-{photo.pk}.jpg", ContentFile(data))
                        count += 1

        # Progress that matches the history
        Stage.objects.filter(site__company=company, name="First floor walling").update(percent_complete=65)
        Stage.objects.filter(site__name="Ruiru Maisonettes", name="Foundation").update(percent_complete=85)
        # A tight cement budget at Ruiru, to show the over-use warning
        ruiru = company.sites.filter(name="Ruiru Maisonettes").first()
        if ruiru:
            used = alerts.material_used_total(ruiru, materials["Cement"])
            ruiru.material_budgets.filter(material=materials["Cement"]).update(planned_quantity=round(float(used) / 0.93))

        for site in company.sites.all():
            for issue in Issue.objects.filter(site=site, date=today):
                alerts.check_report_alerts(issue.report)
            for budget in site.material_budgets.all():
                alerts.check_material_budget(budget)
        alerts.check_schedule(company)
        alerts.check_missing_reports(company, now=timezone.make_aware(datetime.combine(today, time(18, 0)), tz))
        for back in range(1, 4):
            s = create_summary(company, today - timedelta(days=back), regenerate=True)
            s.sent_at = timezone.make_aware(datetime.combine(s.date, time(18, 0)), tz)
            s.save()

        self.stdout.write(self.style.SUCCESS(f"Created {count} demo reports over {o['days']} days."))
