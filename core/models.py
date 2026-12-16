"""
SiteLog data model.

Flow: a Worker sends a WhatsApp message -> a Report is stored -> the AI pipeline
transcribes/describes it and extracts structured records (TaskProgress,
MaterialUsage, Attendance, Issue) -> Alerts and DailySummaries are built from
those records.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


def normalize_phone(phone: str) -> str:
    """Store phones as digits only in international format, e.g. 254712345678."""
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("0") and len(digits) == 10:  # 0712345678 -> 254712345678
        digits = "254" + digits[1:]
    return digits


class Company(models.Model):
    name = models.CharField(max_length=200)
    owner_name = models.CharField(max_length=200, blank=True)
    owner_phone = models.CharField(max_length=20, blank=True, help_text="Receives summaries and can ask questions over WhatsApp")
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="companies", blank=True)
    summary_time = models.TimeField(default="18:00", help_text="Local time the daily summary is sent")
    report_cutoff_time = models.TimeField(default="17:30", help_text="After this, sites with no report are flagged")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "companies"

    def save(self, *args, **kwargs):
        self.owner_phone = normalize_phone(self.owner_phone)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Site(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="sites")
    name = models.CharField(max_length=200)
    aliases = models.CharField(max_length=300, blank=True, help_text="Comma-separated other names workers use, e.g. 'kitengela, plot 14'")
    location = models.CharField(max_length=200, blank=True)
    client_name = models.CharField(max_length=200, blank=True)
    start_date = models.DateField(null=True, blank=True)
    planned_end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def all_names(self):
        names = [self.name] + [a.strip() for a in self.aliases.split(",") if a.strip()]
        return [n.lower() for n in names]

    @property
    def progress_percent(self) -> int:
        stages = list(self.stages.all())
        total = sum(s.weight for s in stages)
        if not total:
            return 0
        return round(sum(s.weight * s.percent_complete for s in stages) / total)


class Stage(models.Model):
    """A planned phase of work, e.g. Foundation, Ground floor slab, Roofing."""

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="stages")
    name = models.CharField(max_length=200)
    order = models.PositiveIntegerField(default=0)
    weight = models.PositiveIntegerField(default=1, help_text="Relative share of the whole project")
    planned_start = models.DateField(null=True, blank=True)
    planned_end = models.DateField(null=True, blank=True)
    percent_complete = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["site", "order"]

    def __str__(self):
        return f"{self.site.name}: {self.name}"

    @property
    def is_behind(self) -> bool:
        return bool(self.planned_end and self.planned_end < timezone.localdate() and self.percent_complete < 100)


class Worker(models.Model):
    class Role(models.TextChoices):
        FOREMAN = "foreman", "Foreman"
        SUPERVISOR = "supervisor", "Site supervisor"
        WORKER = "worker", "Worker"
        STOREKEEPER = "storekeeper", "Storekeeper"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="workers")
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20, unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.FOREMAN)
    default_site = models.ForeignKey(Site, on_delete=models.SET_NULL, null=True, blank=True, related_name="workers")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        self.phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.phone})"


class Material(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="materials")
    name = models.CharField(max_length=100)
    unit = models.CharField(max_length=30, help_text="e.g. bags, tonnes, pieces, m3")
    aliases = models.CharField(max_length=300, blank=True, help_text="Comma-separated, e.g. 'simiti, cement bags'")

    class Meta:
        unique_together = ("company", "name")
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.unit})"

    def all_names(self):
        return [self.name.lower()] + [a.strip().lower() for a in self.aliases.split(",") if a.strip()]


class MaterialBudget(models.Model):
    """Planned quantity of a material for a site, used for over-use alerts."""

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="material_budgets")
    material = models.ForeignKey(Material, on_delete=models.CASCADE)
    planned_quantity = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        unique_together = ("site", "material")
        ordering = ["site", "material"]


class Report(models.Model):
    """One incoming message from the field (text, voice note or photo)."""

    class Kind(models.TextChoices):
        TEXT = "text", "Text"
        AUDIO = "audio", "Voice note"
        IMAGE = "image", "Photo"

    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        PROCESSED = "processed", "Processed"
        NEEDS_REVIEW = "needs_review", "Needs review"
        FAILED = "failed", "Failed"

    worker = models.ForeignKey(Worker, on_delete=models.SET_NULL, null=True, related_name="reports")
    site = models.ForeignKey(Site, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="reports")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    wa_message_id = models.CharField(max_length=200, unique=True, null=True, blank=True)
    wa_media_id = models.CharField(max_length=200, blank=True)
    media_file = models.FileField(upload_to="reports/%Y/%m/%d/", blank=True)
    raw_text = models.TextField(blank=True, help_text="Text body or photo caption")
    transcript = models.TextField(blank=True, help_text="Voice note transcript")
    image_description = models.TextField(blank=True)
    extracted = models.JSONField(null=True, blank=True, help_text="Raw AI extraction, kept for audit")
    ai_summary = models.CharField(max_length=500, blank=True)
    report_date = models.DateField(default=timezone.localdate)
    received_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECEIVED)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"{self.get_kind_display()} from {self.worker} on {self.report_date}"

    @property
    def content_for_ai(self) -> str:
        parts = []
        if self.raw_text:
            parts.append(self.raw_text)
        if self.transcript:
            parts.append(f"[Voice note transcript] {self.transcript}")
        if self.image_description:
            parts.append(f"[Photo description] {self.image_description}")
        return "\n".join(parts)


class TaskProgress(models.Model):
    class Status(models.TextChoices):
        DONE = "done", "Done"
        IN_PROGRESS = "in_progress", "In progress"
        BLOCKED = "blocked", "Blocked"

    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="tasks")
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="task_progress")
    stage = models.ForeignKey(Stage, on_delete=models.SET_NULL, null=True, blank=True)
    date = models.DateField()
    description = models.CharField(max_length=500)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IN_PROGRESS)
    percent_complete = models.PositiveIntegerField(null=True, blank=True, help_text="Stage completion reported, if any")


class MaterialUsage(models.Model):
    class Kind(models.TextChoices):
        USED = "used", "Used"
        RECEIVED = "received", "Delivered to site"

    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="materials")
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="material_usage")
    material = models.ForeignKey(Material, on_delete=models.SET_NULL, null=True, blank=True)
    material_name = models.CharField(max_length=100, help_text="As reported, kept even if not matched")
    date = models.DateField()
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit = models.CharField(max_length=30, blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.USED)


class Attendance(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="attendance")
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField()
    workers_present = models.PositiveIntegerField(null=True, blank=True)
    workers_absent = models.PositiveIntegerField(null=True, blank=True)
    notes = models.CharField(max_length=500, blank=True)


class Issue(models.Model):
    class Category(models.TextChoices):
        DELAY = "delay", "Delay"
        SAFETY = "safety", "Safety"
        EQUIPMENT = "equipment", "Equipment"
        MATERIAL_SHORTAGE = "material_shortage", "Material shortage"
        QUALITY = "quality", "Quality"
        WEATHER = "weather", "Weather"
        LABOUR = "labour", "Labour"
        OTHER = "other", "Other"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="issues", null=True, blank=True)
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="issues")
    date = models.DateField()
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.OTHER)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MEDIUM)
    description = models.TextField()
    resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date", "-id"]


class Alert(models.Model):
    class Kind(models.TextChoices):
        MISSING_REPORT = "missing_report", "No report received"
        MATERIAL_OVERUSE = "material_overuse", "Material over budget"
        HIGH_SEVERITY_ISSUE = "high_issue", "High-severity issue"
        SAFETY = "safety", "Safety concern"
        BEHIND_SCHEDULE = "behind_schedule", "Behind schedule"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="alerts")
    site = models.ForeignKey(Site, on_delete=models.CASCADE, null=True, blank=True, related_name="alerts")
    kind = models.CharField(max_length=30, choices=Kind.choices)
    message = models.TextField()
    dedupe_key = models.CharField(max_length=200, unique=True, help_text="Stops the same alert firing twice")
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    acknowledged = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]


class DailySummary(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="summaries")
    date = models.DateField()
    text = models.TextField()
    data = models.JSONField(default=dict, help_text="Structured numbers behind the text")
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("company", "date")
        ordering = ["-date"]
