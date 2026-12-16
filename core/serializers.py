from rest_framework import serializers

from .media import signed_media_url
from .models import (Alert, Attendance, DailySummary, Issue, Material, MaterialBudget, MaterialUsage, Report, Site,
                     Stage, TaskProgress, Worker, normalize_phone)


class StageSerializer(serializers.ModelSerializer):
    is_behind = serializers.BooleanField(read_only=True)

    class Meta:
        model = Stage
        fields = ["id", "name", "order", "weight", "planned_start", "planned_end", "percent_complete", "is_behind"]


class SiteSerializer(serializers.ModelSerializer):
    progress_percent = serializers.IntegerField(read_only=True)
    stages = StageSerializer(many=True, read_only=True)
    open_issues = serializers.SerializerMethodField()
    last_report_at = serializers.SerializerMethodField()

    class Meta:
        model = Site
        fields = ["id", "name", "aliases", "location", "client_name", "start_date", "planned_end_date", "status",
                  "progress_percent", "stages", "open_issues", "last_report_at"]

    def get_open_issues(self, obj):
        return obj.issues.filter(resolved=False).count()

    def get_last_report_at(self, obj):
        last = obj.reports.order_by("-received_at").first()
        return last.received_at if last else None


class WorkerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Worker
        fields = ["id", "name", "phone", "role", "default_site", "is_active"]
        extra_kwargs = {"phone": {"validators": []}}  # checked below, after normalising the number

    def validate_phone(self, value):
        phone = normalize_phone(value)
        if len(phone) < 9:
            raise serializers.ValidationError("Enter a full phone number, e.g. 0712 345 678 or 254712345678.")
        clash = Worker.objects.filter(phone=phone).exclude(pk=getattr(self.instance, "pk", None))
        if clash.exists():
            raise serializers.ValidationError("This number is already registered to a worker.")
        return phone


class MaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Material
        fields = ["id", "name", "unit", "aliases"]


class MaterialBudgetSerializer(serializers.ModelSerializer):
    material_name = serializers.CharField(source="material.name", read_only=True)

    class Meta:
        model = MaterialBudget
        fields = ["id", "site", "material", "material_name", "planned_quantity"]


class TaskProgressSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskProgress
        fields = ["id", "date", "description", "status", "stage", "percent_complete"]


class MaterialUsageSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialUsage
        fields = ["id", "date", "material", "material_name", "quantity", "unit", "kind"]


class AttendanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = ["id", "date", "workers_present", "workers_absent", "notes"]


class IssueSerializer(serializers.ModelSerializer):
    site_name = serializers.CharField(source="site.name", read_only=True)

    class Meta:
        model = Issue
        fields = ["id", "site", "site_name", "date", "category", "severity", "description", "resolved", "resolved_at"]
        read_only_fields = ["resolved_at"]


class ReportSerializer(serializers.ModelSerializer):
    worker_name = serializers.CharField(source="worker.name", read_only=True, default=None)
    site_name = serializers.CharField(source="site.name", read_only=True, default=None)
    tasks = TaskProgressSerializer(many=True, read_only=True)
    materials = MaterialUsageSerializer(many=True, read_only=True)
    attendance = AttendanceSerializer(many=True, read_only=True)
    issues = IssueSerializer(many=True, read_only=True)
    media_file = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = ["id", "kind", "worker", "worker_name", "site", "site_name", "report_date", "received_at", "status",
                  "raw_text", "transcript", "image_description", "media_file", "ai_summary", "error",
                  "tasks", "materials", "attendance", "issues"]
        read_only_fields = [f for f in fields if f not in ("site", "report_date")]

    def get_media_file(self, report):
        return signed_media_url(report.media_file)


class AlertSerializer(serializers.ModelSerializer):
    site_name = serializers.CharField(source="site.name", read_only=True, default=None)

    class Meta:
        model = Alert
        fields = ["id", "kind", "site", "site_name", "message", "created_at", "sent_at", "acknowledged"]
        read_only_fields = ["kind", "site", "message", "created_at", "sent_at"]


class DailySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = DailySummary
        fields = ["id", "date", "text", "data", "created_at", "sent_at"]


class AskSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=1000)
    days = serializers.IntegerField(min_value=1, max_value=180, default=30)
