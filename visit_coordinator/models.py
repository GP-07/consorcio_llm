"""The trace of a visit: each message from the neighbor and every tool asked for to answer it."""

from django.db import models


class Visit(models.Model):
    scheduled_slot = models.DateTimeField()
    # Another turn offered to the neighbor and not answered yet.
    proposed_slot = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class NeighborMessage(models.Model):
    visit = models.ForeignKey(Visit, on_delete=models.CASCADE, related_name="messages")
    text = models.TextField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class ToolCall(models.Model):
    message = models.ForeignKey(NeighborMessage, on_delete=models.CASCADE, related_name="tool_calls")
    name = models.CharField(max_length=100)
    arguments = models.JSONField()
    # Exactly one of the two is filled: what the tool returned, or why it refused.
    result = models.JSONField(null=True, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class ModelCall(models.Model):
    """What the model answered each time it was asked about a message, and what it cost."""

    message = models.ForeignKey(NeighborMessage, on_delete=models.CASCADE, related_name="model_calls")
    stop_reason = models.CharField(max_length=40)
    content = models.JSONField()
    input_tokens = models.PositiveIntegerField()
    output_tokens = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
