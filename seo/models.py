from django.db import models
from django.utils import timezone

class WebsiteCrawlRun(models.Model):
    start_url = models.URLField()
    same_domain_only = models.BooleanField(default=True)
    max_pages = models.PositiveIntegerField(default=200)
    pages_indexed = models.PositiveIntegerField(default=0)
    pages_failed = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, default="Running")  # Running/Completed/Error
    message = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"WebsiteCrawlRun({self.start_url})"
