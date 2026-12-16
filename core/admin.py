from django.contrib import admin

from . import models as m


class StageInline(admin.TabularInline):
    model = m.Stage
    extra = 0


class BudgetInline(admin.TabularInline):
    model = m.MaterialBudget
    extra = 0


@admin.register(m.Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ["name", "owner_name", "owner_phone", "summary_time"]
    filter_horizontal = ["members"]


@admin.register(m.Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ["name", "company", "location", "status", "progress_percent", "planned_end_date"]
    list_filter = ["company", "status"]
    inlines = [StageInline, BudgetInline]


@admin.register(m.Worker)
class WorkerAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "role", "default_site", "company", "is_active"]
    list_filter = ["company", "role", "is_active"]
    search_fields = ["name", "phone"]


@admin.register(m.Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ["name", "unit", "company"]


class TaskInline(admin.TabularInline):
    model = m.TaskProgress
    extra = 0


class MaterialUsageInline(admin.TabularInline):
    model = m.MaterialUsage
    extra = 0


class IssueInline(admin.TabularInline):
    model = m.Issue
    extra = 0


@admin.register(m.Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["received_at", "worker", "site", "kind", "status", "ai_summary"]
    list_filter = ["status", "kind", "site", "report_date"]
    search_fields = ["raw_text", "transcript", "ai_summary"]
    inlines = [TaskInline, MaterialUsageInline, IssueInline]
    readonly_fields = ["extracted"]
    actions = ["reprocess"]

    @admin.action(description="Re-run AI on selected reports")
    def reprocess(self, request, queryset):
        from .services.processing import process_report

        for report in queryset:
            process_report(report.pk, notify_worker=False)
        self.message_user(request, f"Re-processed {queryset.count()} report(s).")


@admin.register(m.Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ["date", "site", "category", "severity", "description", "resolved"]
    list_filter = ["resolved", "category", "severity", "site"]


@admin.register(m.Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "site", "message", "sent_at", "acknowledged"]
    list_filter = ["kind", "acknowledged"]


@admin.register(m.DailySummary)
class DailySummaryAdmin(admin.ModelAdmin):
    list_display = ["date", "company", "sent_at"]
