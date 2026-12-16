"""REST API for the owner/supervisor dashboard. Everything is scoped to the user's company."""
from datetime import date, timedelta

from django.db.models import Sum
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, throttle_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from ai.llm import LLMError

from . import serializers as s
from .accounts import AskThrottle
from .models import (Alert, Attendance, Company, DailySummary, Issue, Material, MaterialBudget, MaterialUsage, Report,
                     Site, TaskProgress, Worker)
from .services.alerts import material_used_total


def get_company(request) -> Company:
    qs = Company.objects.filter(members=request.user)
    company_id = request.headers.get("X-Company-Id")
    company = qs.filter(pk=company_id).first() if company_id else qs.first()
    if not company:
        raise PermissionDenied("Your account is not linked to a company.")
    return company


def parse_day(value, default=None) -> date:
    if not value:
        return default or timezone.localdate()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError({"date": "Use YYYY-MM-DD"})


class CompanyScoped:
    """Filters querysets by company and rejects references to other companies' records."""

    company_field = "company"
    owned_fk_fields = ("site", "material", "default_site")

    @property
    def company(self):
        if not hasattr(self, "_company"):
            self._company = get_company(self.request)
        return self._company

    def get_queryset(self):
        return super().get_queryset().filter(**{self.company_field: self.company})

    def _check_fks(self, data):
        for field in self.owned_fk_fields:
            obj = data.get(field)
            if obj is None:
                continue
            owner_id = obj.company_id if hasattr(obj, "company_id") else obj.site.company_id
            if owner_id != self.company.pk:
                raise ValidationError({field: "Not found."})

    def perform_create(self, serializer):
        self._check_fks(serializer.validated_data)
        if self.company_field == "company":
            serializer.save(company=self.company)
        else:
            serializer.save()

    def perform_update(self, serializer):
        self._check_fks(serializer.validated_data)
        serializer.save()


class SiteViewSet(CompanyScoped, viewsets.ModelViewSet):
    queryset = Site.objects.prefetch_related("stages")
    serializer_class = s.SiteSerializer

    @action(detail=True)
    def timeline(self, request, pk=None):
        """Everything reported on a site for one day: ?date=YYYY-MM-DD (default today)."""
        site = self.get_object()
        day = parse_day(request.query_params.get("date"))
        reports = Report.objects.filter(site=site, report_date=day).select_related("worker")
        return Response({
            "site": site.name,
            "date": day,
            "reports": s.ReportSerializer(reports, many=True, context={"request": request}).data,
        })

    @action(detail=True)
    def materials(self, request, pk=None):
        """Budget vs. actual use per material, plus the last 14 days of daily use."""
        site = self.get_object()
        budgets = []
        for b in MaterialBudget.objects.filter(site=site).select_related("material"):
            used = float(material_used_total(site, b.material))
            planned = float(b.planned_quantity)
            budgets.append({"material": b.material.name, "unit": b.material.unit, "planned": planned, "used": used,
                            "percent_used": round(used / planned * 100) if planned else None})
        since = timezone.localdate() - timedelta(days=13)  # 14 days including today
        daily = (MaterialUsage.objects.filter(site=site, date__gte=since, kind=MaterialUsage.Kind.USED)
                 .values("date", "material_name").annotate(quantity=Sum("quantity")).order_by("date"))
        return Response({"site": site.name, "progress_percent": site.progress_percent, "budgets": budgets,
                         "daily_use": [{**d, "quantity": float(d["quantity"])} for d in daily]})


class WorkerViewSet(CompanyScoped, viewsets.ModelViewSet):
    queryset = Worker.objects.all()
    serializer_class = s.WorkerSerializer


class MaterialViewSet(CompanyScoped, viewsets.ModelViewSet):
    queryset = Material.objects.all()
    serializer_class = s.MaterialSerializer


class MaterialBudgetViewSet(CompanyScoped, viewsets.ModelViewSet):
    queryset = MaterialBudget.objects.select_related("material", "site")
    serializer_class = s.MaterialBudgetSerializer
    company_field = "site__company"


class ReportViewSet(CompanyScoped, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                    viewsets.GenericViewSet):
    """Reports are created by WhatsApp; the dashboard can fix the site/date and re-run the AI."""

    queryset = Report.objects.select_related("worker", "site").prefetch_related("tasks", "materials", "attendance", "issues")
    serializer_class = s.ReportSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if p.get("site"):
            qs = qs.filter(site_id=p["site"])
        if p.get("date"):
            qs = qs.filter(report_date=parse_day(p["date"]))
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        return qs

    def perform_update(self, serializer):
        """A supervisor corrected the site or date: move the extracted records with the report."""
        self._check_fks(serializer.validated_data)
        report = serializer.save()
        if report.site_id:
            for rel in (report.tasks, report.materials, report.attendance, report.issues):
                rel.update(site=report.site, date=report.report_date)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Supervisor confirms a 'needs review' report is correct."""
        report = self.get_object()
        if not report.site_id:
            raise ValidationError({"site": "Choose the site before approving."})
        report.status = Report.Status.PROCESSED
        report.error = ""
        report.save(update_fields=["status", "error"])
        return Response(s.ReportSerializer(report, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def reprocess(self, request, pk=None):
        from .services.processing import process_report

        report = process_report(self.get_object().pk, notify_worker=False)
        return Response(s.ReportSerializer(report, context={"request": request}).data)


class IssueViewSet(CompanyScoped, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                   viewsets.GenericViewSet):
    queryset = Issue.objects.select_related("site")
    serializer_class = s.IssueSerializer
    company_field = "site__company"

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if p.get("resolved") in ("true", "false"):
            qs = qs.filter(resolved=p["resolved"] == "true")
        if p.get("site"):
            qs = qs.filter(site_id=p["site"])
        if p.get("category"):
            qs = qs.filter(category=p["category"])
        return qs

    def perform_update(self, serializer):
        resolved = serializer.validated_data.get("resolved")
        extra = {"resolved_at": timezone.now() if resolved else None} if resolved is not None else {}
        self._check_fks(serializer.validated_data)
        serializer.save(**extra)


class AlertViewSet(CompanyScoped, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = Alert.objects.select_related("site")
    serializer_class = s.AlertSerializer


class DailySummaryViewSet(CompanyScoped, viewsets.ReadOnlyModelViewSet):
    queryset = DailySummary.objects.all()
    serializer_class = s.DailySummarySerializer

    @action(detail=False, methods=["post"])
    def generate(self, request):
        """Build (or rebuild) the summary for a day without sending it. Body: {"date": "YYYY-MM-DD"}"""
        from .services.summaries import create_summary

        summary = create_summary(self.company, parse_day(request.data.get("date")), regenerate=True)
        return Response(s.DailySummarySerializer(summary).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def dashboard(request):
    """One call for the owner's home screen."""
    company = get_company(request)
    today = timezone.localdate()
    sites = []
    for site in company.sites.filter(status="active").prefetch_related("stages"):
        att = Attendance.objects.filter(site=site, date=today).aggregate(p=Sum("workers_present"))
        sites.append({
            "id": site.pk,
            "name": site.name,
            "progress_percent": site.progress_percent,
            "reported_today": Report.objects.filter(site=site, report_date=today).exists(),
            "workers_today": att["p"],
            "tasks_today": TaskProgress.objects.filter(site=site, date=today).count(),
            "open_issues": site.issues.filter(resolved=False).count(),
            "behind_stages": [st.name for st in site.stages.all() if st.is_behind],
        })
    return Response({
        "company": company.name,
        "date": today,
        "sites": sites,
        "unacknowledged_alerts": s.AlertSerializer(
            Alert.objects.filter(company=company, acknowledged=False)[:20], many=True).data,
        "reports_needing_review": Report.objects.filter(company=company, status__in=["needs_review", "failed"]).count(),
    })


@api_view(["POST"])
@throttle_classes([AskThrottle])
def ask(request):
    """Ask a plain-language question about the company's sites. Body: {"question": "...", "days": 30}"""
    from .services.qa import answer_question

    company = get_company(request)
    ser = s.AskSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    try:
        answer = answer_question(company, ser.validated_data["question"], ser.validated_data["days"])
    except LLMError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"question": ser.validated_data["question"], "answer": answer})
