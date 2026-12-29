from decimal import Decimal
from unittest.mock import Mock

import pytest
from anthropic.types import Message, TextBlock, Usage

from ai.models import LlmCall
from ai.shared.llm import collect_calls, create_message

MILLION = 1_000_000


def build_client(model="claude-haiku-5-5", **usage):
    client = Mock()
    client.messages.create.return_value = Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=model,
        content=[TextBlock(type="text", text="ok")],
        stop_reason="end_turn",
        usage=Usage(**({"input_tokens": 1, "output_tokens": 1} | usage)),
    )
    return client


@pytest.mark.django_db
def test_a_call_is_recorded_with_what_it_cost():
    client = build_client(
        input_tokens=MILLION,
        output_tokens=MILLION,
        cache_creation_input_tokens=MILLION,
        cache_read_input_tokens=MILLION,
    )

    response = create_message(client, LlmCall.Component.INVESTIGATOR, model="claude-haiku-5-5", max_tokens=10)

    assert response == client.messages.create.return_value
    client.messages.create.assert_called_once_with(model="claude-haiku-5-5", max_tokens=10)
    call = LlmCall.objects.get()
    assert (call.component, call.source, call.model, call.stop_reason) == (
        "investigator",
        "app",
        "claude-haiku-5-5",
        "end_turn",
    )
    assert call.cost_usd == Decimal("0.735")
    assert call.latency_ms >= 0


@pytest.mark.django_db
def test_a_model_without_a_price_is_recorded_without_a_cost():
    create_message(build_client(model="claude-new"), LlmCall.Component.INVESTIGATOR)

    assert LlmCall.objects.get().cost_usd is None


@pytest.mark.django_db
def test_collected_calls_are_handed_over_instead_of_saved():
    with collect_calls() as calls:
        create_message(build_client(), LlmCall.Component.VISIT_COORDINATOR)

    assert [call.component for call in calls] == ["visit_coordinator"]
    assert not LlmCall.objects.exists()
