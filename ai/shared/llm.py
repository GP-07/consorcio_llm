"""The one door to the model: every answer is timed, priced and recorded."""

import logging
import time
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal

from ai.models import LlmCall
from ai.shared import constants

logger = logging.getLogger(__name__)

# While somebody is collecting, calls are handed over instead of being saved.
collected_calls: ContextVar[list | None] = ContextVar("collected_calls", default=None)


def create_message(client, component: LlmCall.Component, incident_id: int | None = None, **request):
    # Beta features, such as fallbacks, live behind another door of the SDK.
    messages = client.beta.messages if "betas" in request else client.messages
    started = time.perf_counter()
    response = messages.create(**request)
    latency_ms = round((time.perf_counter() - started) * 1000)
    call = build_call(component, incident_id, response, latency_ms)
    logger.info(
        constants.MODEL_RESPONSE_LOG,
        call.component,
        call.stop_reason,
        call.input_tokens,
        call.output_tokens,
        call.latency_ms,
        call.cost_usd,
    )
    store(call)
    return response


def build_call(component, incident_id, response, latency_ms) -> LlmCall:
    call = LlmCall(
        component=component,
        incident_id=incident_id,
        model=response.model,
        stop_reason=response.stop_reason,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        cache_creation_input_tokens=response.usage.cache_creation_input_tokens or 0,
        cache_read_input_tokens=response.usage.cache_read_input_tokens or 0,
        latency_ms=latency_ms,
    )
    call.cost_usd = compute_cost(call)
    return call


def compute_cost(call: LlmCall) -> Decimal | None:
    prices = constants.PRICES_USD_PER_MILLION_TOKENS.get(call.model)
    if prices is None:
        # The answer is already paid for: it is kept, without a price, rather than lost.
        logger.warning(constants.MISSING_PRICE_LOG, call.model)
        return None
    total = sum(getattr(call, tokens_field) * price for tokens_field, price in prices.items())
    return total / constants.TOKENS_PER_PRICE


def store(call: LlmCall) -> None:
    calls = collected_calls.get()
    if calls is None:
        call.save()
    else:
        calls.append(call)


@contextmanager
def collect_calls():
    """Keep the calls in memory, so that rolling a transaction back does not lose them."""
    calls = []
    token = collected_calls.set(calls)
    try:
        yield calls
    finally:
        collected_calls.reset(token)
