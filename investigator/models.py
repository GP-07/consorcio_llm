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


class Investigation(models.Model):
    """What the model found in a report and what the building's rules make of it. Only a proposal."""

    report = models.ForeignKey(PlumberReport, on_delete=models.CASCADE, related_name="investigations")
    # Exactly what the model was told, other incidents' reports included.
    model_input = models.JSONField(default=dict, blank=True)
    findings = models.JSONField()
    proposed_responsible = models.CharField(max_length=30)
    # Longer than a unit code: it is what the model wrote, nobody validated it yet.
    proposed_unit = models.CharField(max_length=100, blank=True)
    # The age the rules used, so the proposal can be explained later.
    building_age_years = models.IntegerField()
    model = models.CharField(max_length=100)
    input_tokens = models.PositiveIntegerField()
    output_tokens = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
