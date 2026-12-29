from django.db import models

from incident_workflow.stages import Event, Stage
from investigator.models import Incident


class IncidentWorkflow(models.Model):
    incident = models.OneToOneField(Incident, on_delete=models.CASCADE, related_name="workflow")
    stage = models.CharField(max_length=30, choices=Stage.choices, default=Stage.REPORTED)
    # Empty until the administration approves. The model's proposal is never stored here.
    responsible = models.CharField(max_length=30, blank=True)
    responsible_unit = models.CharField(max_length=10, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class InvolvedUnit(models.Model):
    """A unit other than the reporting one that takes part in the incident."""

    workflow = models.ForeignKey(IncidentWorkflow, on_delete=models.CASCADE, related_name="involved_units")
    unit = models.CharField(max_length=10)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["workflow", "unit"], name="unique_involved_unit_per_workflow")
        ]


class StageChange(models.Model):
    """History of the incident: one row per move."""

    workflow = models.ForeignKey(IncidentWorkflow, on_delete=models.CASCADE, related_name="changes")
    from_stage = models.CharField(max_length=30, choices=Stage.choices)
    to_stage = models.CharField(max_length=30, choices=Stage.choices)
    event = models.CharField(max_length=30, choices=Event.choices)
    # For the administration only: it may say who pays.
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
