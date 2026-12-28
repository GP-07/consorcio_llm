from django.db import models


class Incident(models.Model):
    reporting_unit = models.CharField(max_length=10)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class PlumberReport(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="plumber_reports")
    inspected_unit = models.CharField(max_length=10)
    findings = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
