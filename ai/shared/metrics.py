"""What Prometheus reads, built from the LlmCall table each time it asks.

Counting in memory would miss every call made by a command, which ends before Prometheus can ask it.
"""

from decimal import Decimal
from itertools import product

from django.db.models import Count, Q, Sum
from prometheus_client.core import CounterMetricFamily, HistogramMetricFamily
from prometheus_client.registry import Collector

from ai.models import LlmCall
from ai.shared import constants

# No incident label: one series per incident would grow without limit. That question goes to the database.
SERIES_LABELS = ("component", "source", "model")


class LlmCallCollector(Collector):
    def collect(self):
        yield build_calls_metric()
        yield build_tokens_metric()
        yield build_cost_metric()
        yield build_unpriced_calls_metric()
        yield build_latency_metric()


def build_calls_metric() -> CounterMetricFamily:
    labels = (*SERIES_LABELS, "stop_reason")
    metric = CounterMetricFamily(constants.CALLS_METRIC, constants.CALLS_METRIC_HELP, labels=labels)
    for row in LlmCall.objects.values(*labels).annotate(total=Count("id")).order_by(*labels):
        metric.add_metric([row[label] for label in labels], row["total"])
    return metric


def build_tokens_metric() -> CounterMetricFamily:
    labels = (*SERIES_LABELS, "type")
    metric = CounterMetricFamily(constants.TOKENS_METRIC, constants.TOKENS_METRIC_HELP, labels=labels)
    sums = {token_type: Sum(field) for token_type, field in constants.TOKEN_FIELDS_BY_TYPE.items()}
    for series, row in read_series(**sums).items():
        for token_type in constants.TOKEN_FIELDS_BY_TYPE:
            metric.add_metric([*series, token_type], row.get(token_type, 0))
    return metric


def build_cost_metric() -> CounterMetricFamily:
    metric = CounterMetricFamily(constants.COST_METRIC, constants.COST_METRIC_HELP, labels=SERIES_LABELS)
    for series, row in read_series(cost=Sum("cost_usd")).items():
        metric.add_metric(series, float(row.get("cost") or Decimal(0)))
    return metric


def build_unpriced_calls_metric() -> CounterMetricFamily:
    """Above zero, the cost is lower than what was really spent."""
    metric = CounterMetricFamily(constants.UNPRICED_METRIC, constants.UNPRICED_METRIC_HELP, labels=["model"])
    unpriced = LlmCall.objects.filter(cost_usd=None).values("model").annotate(total=Count("id"))
    for row in unpriced.order_by("model"):
        metric.add_metric([row["model"]], row["total"])
    return metric


def build_latency_metric() -> HistogramMetricFamily:
    metric = HistogramMetricFamily(
        constants.LATENCY_METRIC, constants.LATENCY_METRIC_HELP, labels=SERIES_LABELS
    )
    # Each bucket counts the calls that took at most that long.
    buckets = {
        f"bucket_{position}": Count("id", filter=Q(latency_ms__lte=seconds * 1000))
        for position, seconds in enumerate(constants.LATENCY_BUCKETS_SECONDS)
    }
    for series, row in read_series(total=Count("id"), milliseconds=Sum("latency_ms"), **buckets).items():
        counts = [
            (str(seconds), row.get(f"bucket_{position}", 0))
            for position, seconds in enumerate(constants.LATENCY_BUCKETS_SECONDS)
        ]
        counts.append(("+Inf", row.get("total", 0)))
        metric.add_metric(series, buckets=counts, sum_value=row.get("milliseconds", 0) / 1000)
    return metric


def read_series(**aggregations) -> dict[tuple, dict]:
    """Aggregate by series. A series with no calls yet is there too, empty.

    Prometheus only sees an increase between two readings: a series that shows up already
    above zero would lose its first spend.
    """
    expected = product(
        LlmCall.Component.values, LlmCall.Source.values, constants.PRICES_USD_PER_MILLION_TOKENS
    )
    series = {key: {} for key in expected}
    for row in LlmCall.objects.values(*SERIES_LABELS).annotate(**aggregations).order_by(*SERIES_LABELS):
        series[tuple(row[label] for label in SERIES_LABELS)] = row
    return series
