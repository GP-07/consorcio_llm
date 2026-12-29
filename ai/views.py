from django.http import HttpResponse
from django.views.decorators.http import require_GET
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, generate_latest

from ai.shared.metrics import LlmCallCollector


@require_GET
def metrics(request):
    # A registry of its own: only what comes from the database, nothing of this process.
    registry = CollectorRegistry()
    registry.register(LlmCallCollector())
    return HttpResponse(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)
