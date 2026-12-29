from decimal import Decimal

import pytest
from prometheus_client.parser import text_string_to_metric_families

from ai.models import LlmCall

MODEL = "claude-haiku-5-5"


def record_call(**fields):
    defaults = {
        "component": LlmCall.Component.INVESTIGATOR,
        "model": MODEL,
        "stop_reason": "end_turn",
        "input_tokens": 100,
        "output_tokens": 10,
        "latency_ms": 1500,
        "cost_usd": Decimal("0.25"),
    }
    return LlmCall.objects.create(**(defaults | fields))


def read_metrics(client):
    """Every sample of /metrics, found by its name and labels."""
    response = client.get("/metrics")
    assert response.status_code == 200
    return {
        (sample.name, frozenset(sample.labels.items())): sample.value
        for family in text_string_to_metric_families(response.content.decode())
        for sample in family.samples
    }


def read_sample(samples, name, component="investigator", source="app", model=MODEL, **labels):
    series = {"component": component, "source": source, "model": model} | labels
    return samples[(name, frozenset(series.items()))]


@pytest.mark.django_db
def test_cost_tokens_and_calls_are_added_up_by_series(client):
    record_call()
    record_call(cost_usd=Decimal("0.5"), input_tokens=200)
    record_call(source=LlmCall.Source.EVAL, cost_usd=Decimal("2"))

    samples = read_metrics(client)

    assert read_sample(samples, "consorcio_llm_cost_usd_total") == 0.75
    assert read_sample(samples, "consorcio_llm_cost_usd_total", source="eval") == 2
    assert read_sample(samples, "consorcio_llm_tokens_total", type="input") == 300
    assert read_sample(samples, "consorcio_llm_calls_total", stop_reason="end_turn") == 2


@pytest.mark.django_db
def test_each_latency_bucket_counts_the_calls_that_took_at_most_that_long(client):
    record_call(latency_ms=400)
    record_call(latency_ms=2000)
    record_call(latency_ms=60000)

    samples = read_metrics(client)

    name = "consorcio_llm_call_latency_seconds"
    counted = [read_sample(samples, f"{name}_bucket", le=limit) for limit in ("0.5", "1", "2", "32", "+Inf")]
    assert counted == [1, 1, 2, 2, 3]
    assert read_sample(samples, f"{name}_sum") == 62.4


@pytest.mark.django_db
def test_a_series_without_calls_starts_at_zero(client):
    samples = read_metrics(client)

    assert read_sample(samples, "consorcio_llm_cost_usd_total", component="visit_coordinator", source="eval") == 0
    assert read_sample(samples, "consorcio_llm_call_latency_seconds_count") == 0


@pytest.mark.django_db
def test_calls_without_a_price_are_counted_apart(client):
    record_call(model="claude-new", cost_usd=None)

    samples = read_metrics(client)

    assert samples[("consorcio_llm_calls_without_price_total", frozenset({("model", "claude-new")}))] == 1
    assert read_sample(samples, "consorcio_llm_cost_usd_total", model="claude-new") == 0


@pytest.mark.django_db
def test_prometheus_can_read_it_from_its_container(client):
    response = client.get("/metrics", HTTP_HOST="host.docker.internal:8765")

    assert response.status_code == 200
