"""
Tests run without any API keys: the LLM and WhatsApp sending are mocked.
Run: python manage.py test
"""
import hashlib
import hmac
import json
from datetime import datetime, time, timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from ai.llm import LLMError
from core.models import (Alert, Attendance, Company, Issue, MaterialBudget, MaterialUsage, Report, Site, Stage,
                         TaskProgress, Worker)
from core.services import alerts, summaries
from core.services.processing import process_report

FOREMAN = "254700000002"
OWNER = "254700000001"

GOOD_EXTRACTION = {
    "site_name": "Kitengela Apartments",
    "report_date": None,
    "tasks": [
        {"description": "First floor walling", "stage": "First floor walling", "status": "in_progress",
         "stage_percent_complete": 60},
        {"description": "Columns for staircase cast", "stage": None, "status": "done"},
    ],
    "materials": [
        {"name": "simiti", "quantity": 45, "unit": "bags", "kind": "used"},
        {"name": "Steel bars", "quantity": 30, "unit": "pieces", "kind": "used"},
        {"name": "Sand", "quantity": 10, "unit": "tonnes", "kind": "received"},
    ],
    "attendance": {"workers_present": 12, "workers_absent": 2, "notes": ""},
    "issues": [{"category": "equipment", "severity": "high", "description": "Concrete mixer broke down at 2pm"}],
    "summary": "Walling 60% done, mixer broke down.",
    "confidence": 0.92,
    "reply_to_worker": "Asante Juma! Nimeandika: walling 60%, simiti bags 45, nondo 30, mixer imeharibika.",
}


def fake_llm(structured=None, text="ok"):
    llm = mock.Mock()
    llm.structured.return_value = structured if structured is not None else GOOD_EXTRACTION
    llm.text.return_value = text
    return llm


class Base(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))
        self.company = Company.objects.get(name="Baraka Builders Ltd")
        self.kitengela = Site.objects.get(name="Kitengela Apartments")
        self.foreman = Worker.objects.get(phone=FOREMAN)
        self.sent = []
        p = mock.patch("whatsapp.client.send_text", side_effect=lambda to, body: self.sent.append((to, body)))
        p.start()
        self.addCleanup(p.stop)

    def text_report(self, body="Leo tumefanya walling...", worker=None):
        worker = worker or self.foreman
        return Report.objects.create(worker=worker, company=worker.company, site=worker.default_site,
                                     kind=Report.Kind.TEXT, raw_text=body)

    def use_llm(self, llm):
        for target in ("ai.extraction.get_llm", "core.services.qa.get_llm", "core.services.summaries.get_llm"):
            p = mock.patch(target, return_value=llm)
            p.start()
            self.addCleanup(p.stop)
        return llm


class PipelineTests(Base):
    def test_text_report_creates_structured_records(self):
        self.use_llm(fake_llm())
        report = process_report(self.text_report().pk)

        self.assertEqual(report.status, Report.Status.PROCESSED)
        self.assertEqual(report.site, self.kitengela)
        self.assertEqual(TaskProgress.objects.filter(report=report).count(), 2)
        cement = MaterialUsage.objects.get(report=report, material__name="Cement")  # matched via alias "simiti"
        self.assertEqual(cement.quantity, Decimal("45.00"))
        self.assertEqual(MaterialUsage.objects.get(report=report, material__name="Sand").kind, "received")
        self.assertEqual(Attendance.objects.get(report=report).workers_present, 12)
        self.assertEqual(Stage.objects.get(site=self.kitengela, name="First floor walling").percent_complete, 60)
        # high-severity issue -> alert to owner, and a confirmation back to the foreman
        self.assertTrue(Alert.objects.filter(kind=Alert.Kind.HIGH_SEVERITY_ISSUE, site=self.kitengela).exists())
        self.assertIn(OWNER, [to for to, _ in self.sent])
        self.assertIn((FOREMAN, GOOD_EXTRACTION["reply_to_worker"]), self.sent)

    def test_reprocessing_replaces_records_not_duplicates(self):
        self.use_llm(fake_llm())
        r = self.text_report()
        process_report(r.pk)
        process_report(r.pk, notify_worker=False)
        self.assertEqual(MaterialUsage.objects.filter(report=r).count(), 3)
        self.assertEqual(Alert.objects.filter(kind=Alert.Kind.HIGH_SEVERITY_ISSUE).count(), 1)

    def test_low_confidence_needs_review(self):
        self.use_llm(fake_llm({**GOOD_EXTRACTION, "confidence": 0.3}))
        self.assertEqual(process_report(self.text_report().pk).status, Report.Status.NEEDS_REVIEW)

    def test_unknown_site_without_default_needs_review_and_asks_worker(self):
        self.foreman.default_site = None
        self.foreman.save()
        self.use_llm(fake_llm({**GOOD_EXTRACTION, "site_name": "Mombasa road godown"}))
        report = process_report(self.text_report(worker=self.foreman).pk)
        self.assertEqual(report.status, Report.Status.NEEDS_REVIEW)
        self.assertIsNone(report.site)
        self.assertFalse(TaskProgress.objects.filter(report=report).exists())
        self.assertIn("which site", self.sent[-1][1])

    def test_site_matched_by_alias_overrides_default(self):
        self.use_llm(fake_llm({**GOOD_EXTRACTION, "site_name": "ruiru"}))
        self.assertEqual(process_report(self.text_report().pk).site.name, "Ruiru Maisonettes")

    def test_hallucinated_date_is_ignored(self):
        self.use_llm(fake_llm({**GOOD_EXTRACTION, "report_date": "2019-01-01"}))
        self.assertEqual(process_report(self.text_report().pk).report_date, timezone.localdate())

    def test_yesterday_date_is_accepted(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        self.use_llm(fake_llm({**GOOD_EXTRACTION, "report_date": yesterday.isoformat()}))
        report = process_report(self.text_report("Jana tulimaliza...").pk)
        self.assertEqual(report.report_date, yesterday)
        self.assertEqual(TaskProgress.objects.filter(report=report).first().date, yesterday)

    def test_llm_failure_marks_failed_and_apologises(self):
        llm = fake_llm()
        llm.structured.side_effect = LLMError("timeout")
        self.use_llm(llm)
        report = process_report(self.text_report().pk)
        self.assertEqual(report.status, Report.Status.FAILED)
        self.assertIn("Samahani", self.sent[-1][1])

    def test_photo_report_is_described_then_extracted(self):
        llm = self.use_llm(fake_llm({**GOOD_EXTRACTION, "issues": [
            {"category": "safety", "severity": "high", "description": "Two workers on scaffolding without helmets"}]}))
        llm.text.return_value = "Blockwork on first floor. Two workers on scaffolding without helmets."
        r = Report.objects.create(worker=self.foreman, company=self.company, site=self.kitengela,
                                  kind=Report.Kind.IMAGE, raw_text="first floor", wa_media_id="m1")
        with mock.patch("whatsapp.client.download_media", return_value=(b"\xff\xd8fakejpeg", "image/jpeg")):
            report = process_report(r.pk)
        self.assertIn("helmets", report.image_description)
        self.assertTrue(Alert.objects.filter(kind=Alert.Kind.SAFETY).exists())

    def test_voice_note_is_transcribed(self):
        self.use_llm(fake_llm())
        r = Report.objects.create(worker=self.foreman, company=self.company, site=self.kitengela,
                                  kind=Report.Kind.AUDIO, wa_media_id="a1")
        with mock.patch("whatsapp.client.download_media", return_value=(b"OggS", "audio/ogg; codecs=opus")), \
                mock.patch("ai.transcription.transcribe", return_value="Leo tumetumia bags arobaini na tano"):
            report = process_report(r.pk)
        self.assertEqual(report.transcript, "Leo tumetumia bags arobaini na tano")
        self.assertTrue(report.media_file.name.endswith(".ogg"))
        self.assertEqual(report.status, Report.Status.PROCESSED)


class AlertTests(Base):
    def test_material_overuse_alert_fires_once(self):
        self.use_llm(fake_llm())
        cement = self.company.materials.get(name="Cement")
        first = process_report(self.text_report().pk)
        MaterialUsage.objects.create(report=first, site=self.kitengela, material=cement,
                                     material_name="Cement", date=timezone.localdate(), quantity=1160)
        budget = MaterialBudget.objects.get(site=self.kitengela, material=cement)
        self.assertIsNotNone(alerts.check_material_budget(budget))  # 1205 of 1200
        self.assertIsNone(alerts.check_material_budget(budget))     # deduplicated
        self.assertIn("Cement", Alert.objects.get(kind=Alert.Kind.MATERIAL_OVERUSE).message)

    def test_missing_report_only_after_cutoff(self):
        today = timezone.localdate()
        tz = timezone.get_current_timezone()
        before = timezone.make_aware(datetime.combine(today, time(12, 0)), tz)
        after = timezone.make_aware(datetime.combine(today, time(18, 0)), tz)
        self.assertEqual(alerts.check_missing_reports(self.company, now=before), [])
        self.text_report()  # Kitengela reported
        raised = alerts.check_missing_reports(self.company, now=after)
        self.assertEqual({a.site.name for a in raised}, {"Ruiru Maisonettes", "Syokimau Warehouse"})

    def test_behind_schedule(self):
        raised = alerts.check_schedule(self.company)
        # Ruiru foundation (due 2 days ago, 70%) and Kitengela... walling is not yet due
        names = {a.site.name for a in raised}
        self.assertIn("Ruiru Maisonettes", names)
        self.assertNotIn("Kitengela Apartments", names)


class SummaryTests(Base):
    def test_summary_text(self):
        self.use_llm(fake_llm())
        process_report(self.text_report().pk)
        summary = summaries.create_summary(self.company, timezone.localdate(), regenerate=True)
        self.assertIn("Kitengela Apartments", summary.text)
        self.assertIn("Cement: used 45 bags", summary.text)
        self.assertIn("Sand: received 10 tonnes", summary.text)
        self.assertIn("12 on site, 2 absent", summary.text)
        self.assertIn("Concrete mixer broke down", summary.text)
        self.assertIn("No report from: Ruiru Maisonettes, Syokimau Warehouse", summary.text)

    def test_summary_task_sends_once(self):
        from core.tasks import send_due_daily_summaries

        self.company.summary_time = time(0, 0)
        self.company.save()
        with mock.patch("whatsapp.client.send_summary") as send:
            self.assertEqual(send_due_daily_summaries(), 1)
            self.assertEqual(send_due_daily_summaries(), 0)
            send.assert_called_once()


@override_settings(WHATSAPP_APP_SECRET="s3cret", WHATSAPP_VERIFY_TOKEN="verify-me")
class WebhookTests(Base):
    def payload(self, msg):
        return json.dumps({"entry": [{"changes": [{"value": {
            "contacts": [{"wa_id": msg["from"], "profile": {"name": "Juma"}}], "messages": [msg]}}]}]}).encode()

    def post(self, body, secret="s3cret"):
        sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return self.client.post("/whatsapp/webhook/", body, content_type="application/json",
                                HTTP_X_HUB_SIGNATURE_256=sig)

    def test_verification(self):
        ok = self.client.get("/whatsapp/webhook/", {"hub.mode": "subscribe", "hub.verify_token": "verify-me",
                                                    "hub.challenge": "123"})
        self.assertEqual(ok.content, b"123")
        bad = self.client.get("/whatsapp/webhook/", {"hub.mode": "subscribe", "hub.verify_token": "nope"})
        self.assertEqual(bad.status_code, 403)

    def test_text_message_end_to_end_and_duplicates_ignored(self):
        self.use_llm(fake_llm())
        body = self.payload({"from": FOREMAN, "id": "wamid.1", "type": "text", "text": {"body": "Leo..."}})
        self.assertEqual(self.post(body).status_code, 200)
        self.assertEqual(self.post(body).status_code, 200)  # WhatsApp retry
        self.assertEqual(Report.objects.filter(wa_message_id="wamid.1").count(), 1)
        self.assertEqual(Report.objects.get(wa_message_id="wamid.1").status, Report.Status.PROCESSED)

    def test_bad_signature_rejected(self):
        body = self.payload({"from": FOREMAN, "id": "wamid.2", "type": "text", "text": {"body": "x"}})
        self.assertEqual(self.post(body, secret="wrong").status_code, 403)
        self.assertFalse(Report.objects.exists())

    def test_owner_question_is_answered(self):
        llm = self.use_llm(fake_llm(text="Kitengela has used 45 bags of cement this week."))
        body = self.payload({"from": OWNER, "id": "wamid.3", "type": "text",
                             "text": {"body": "How much cement has Kitengela used this week?"}})
        self.post(body)
        self.assertEqual(self.sent[-1], (OWNER, "Kitengela has used 45 bags of cement this week."))
        self.assertIn("Kitengela Apartments", llm.text.call_args.kwargs["content"])

    def test_unregistered_number(self):
        self.post(self.payload({"from": "254799999999", "id": "wamid.4", "type": "text", "text": {"body": "hi"}}))
        self.assertIn("isn't registered", self.sent[-1][1])
        self.assertFalse(Report.objects.exists())


class ApiTests(Base):
    def setUp(self):
        super().setUp()
        self.api = APIClient()
        self.api.credentials(HTTP_AUTHORIZATION="Token " + Token.objects.get(user__username="demo").key)

    def test_dashboard(self):
        res = self.api.get("/api/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["sites"]), 3)

    def test_requires_auth(self):
        self.assertEqual(APIClient().get("/api/sites/").status_code, 401)

    def test_companies_are_isolated(self):
        other = Company.objects.create(name="Other Co")
        other_site = Site.objects.create(company=other, name="Secret site")
        Issue.objects.create(site=other_site, date=timezone.localdate(), description="hidden")
        names = [x["name"] for x in self.api.get("/api/sites/").data["results"]]
        self.assertNotIn("Secret site", names)
        self.assertEqual(self.api.get(f"/api/sites/{other_site.pk}/").status_code, 404)
        self.assertEqual(self.api.get("/api/issues/").data["count"], 0)
        res = self.api.post("/api/workers/", {"name": "x", "phone": "0711000000", "default_site": other_site.pk})
        self.assertEqual(res.status_code, 400)

    def test_resolve_issue(self):
        issue = Issue.objects.create(site=self.kitengela, date=timezone.localdate(), description="Leak")
        res = self.api.patch(f"/api/issues/{issue.pk}/", {"resolved": True}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertIsNotNone(res.data["resolved_at"])

    def test_ask_and_materials(self):
        self.use_llm(fake_llm(text="45 bags."))
        process_report(self.text_report().pk)
        self.assertEqual(self.api.post("/api/ask/", {"question": "cement?"}, format="json").data["answer"], "45 bags.")
        mats = self.api.get(f"/api/sites/{self.kitengela.pk}/materials/").data
        cement = next(b for b in mats["budgets"] if b["material"] == "Cement")
        self.assertEqual(cement["used"], 45.0)

    def test_fix_site_moves_records_then_approve(self):
        self.use_llm(fake_llm({**GOOD_EXTRACTION, "confidence": 0.3}))
        report = process_report(self.text_report().pk)
        ruiru = Site.objects.get(name="Ruiru Maisonettes")
        res = self.api.patch(f"/api/reports/{report.pk}/", {"site": ruiru.pk}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(all(m.site_id == ruiru.pk for m in MaterialUsage.objects.filter(report=report)))
        res = self.api.post(f"/api/reports/{report.pk}/approve/")
        self.assertEqual(res.data["status"], "processed")

    def test_demo_history_seeds(self):
        call_command("seed_history", stdout=open("/dev/null", "w"))
        self.assertGreater(Report.objects.count(), 20)
        self.assertEqual(self.api.get("/api/dashboard/").status_code, 200)

    def test_phone_normalised(self):
        self.api.post("/api/workers/", {"name": "New", "phone": "0711 222 333"}, format="json")
        self.assertTrue(Worker.objects.filter(phone="254711222333").exists())


class AccountTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # throttle counters
        self.api = APIClient()

    def signup(self, **over):
        body = {"name": "Amina Otieno", "email": "Amina@Example.com", "password": "strong-pass-9081",
                "company_name": "Otieno Contractors"} | over
        return self.api.post("/api/auth/signup/", body, format="json")

    def test_signup_creates_user_company_and_token(self):
        res = self.signup()
        self.assertEqual(res.status_code, 201, res.data)
        user = get_user_model().objects.get(username="amina@example.com")
        self.assertFalse(user.is_staff)
        self.assertEqual(Company.objects.get(members=user).name, "Otieno Contractors")
        self.api.credentials(HTTP_AUTHORIZATION="Token " + res.data["token"])
        me = self.api.get("/api/auth/me/").data
        self.assertEqual(me["company"], "Otieno Contractors")
        self.assertEqual(self.api.get("/api/dashboard/").data["sites"], [])

    def test_sign_in_with_email_any_case(self):
        self.signup()
        res = self.api.post("/api/auth/token/", {"username": " AMINA@example.com ", "password": "strong-pass-9081"},
                            format="json")
        self.assertEqual(res.status_code, 200)
        bad = self.api.post("/api/auth/token/", {"username": "amina@example.com", "password": "nope"}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_duplicate_email_and_weak_password_rejected(self):
        self.signup()
        self.assertIn("email", self.signup(email="amina@example.com").data)
        self.assertIn("password", self.signup(email="b@example.com", password="123").data)

    def test_new_company_sees_only_its_own_data_and_can_add_sites_and_workers(self):
        other = Company.objects.create(name="Someone Else")
        Site.objects.create(company=other, name="Secret Site")
        Worker.objects.create(company=other, name="Taken", phone="254711000111")
        self.api.credentials(HTTP_AUTHORIZATION="Token " + self.signup().data["token"])
        self.assertEqual(self.api.get("/api/sites/").data["count"], 0)

        site = self.api.post("/api/sites/", {"name": "Juja Flats", "location": "Juja"}, format="json")
        self.assertEqual(site.status_code, 201, site.data)
        w = self.api.post("/api/workers/", {"name": "Otieno", "phone": "0722 000 111", "default_site": site.data["id"]},
                          format="json")
        self.assertEqual(w.status_code, 201, w.data)
        self.assertEqual(w.data["phone"], "254722000111")
        clash = self.api.post("/api/workers/", {"name": "X", "phone": "0711000111"}, format="json")
        self.assertEqual(clash.status_code, 400)
        self.assertIn("phone", clash.data)

    def test_sign_in_is_rate_limited(self):
        codes = [self.api.post("/api/auth/token/", {"username": "x", "password": "y"}, format="json").status_code
                 for _ in range(12)]
        self.assertEqual(codes[-1], 429)
