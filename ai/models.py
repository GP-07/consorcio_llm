"""One row for every answer of the model we paid for, from the app or from an eval."""

from django.db import models

from investigator.models import Incident


class LlmCall(models.Model):
    class Component(models.TextChoices):
        INVESTIGATOR = "investigator"
        VISIT_COORDINATOR = "visit_coordinator"
        JUDGE = "judge"

    class Source(models.TextChoices):
        APP = "app"
        EVAL = "eval"

    component = models.CharField(max_length=40, choices=Component.choices)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.APP)
    # Empty for evals and for trials from the console that belong to no incident.
    incident = models.ForeignKey(
        Incident, on_delete=models.SET_NULL, null=True, blank=True, related_name="llm_calls"
    )
    model = models.CharField(max_length=100)
    stop_reason = models.CharField(max_length=40)
    input_tokens = models.PositiveIntegerField()
    output_tokens = models.PositiveIntegerField()
    cache_creation_input_tokens = models.PositiveIntegerField(default=0)
    cache_read_input_tokens = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField()
    # Priced when the call is made, so a later price change does not rewrite history.
    cost_usd = models.DecimalField(max_digits=12, decimal_places=8, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["id"]
