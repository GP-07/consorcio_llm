import json
from unittest.mock import Mock

import pytest
from anthropic.types import Message, TextBlock, ToolUseBlock, Usage

from ai.models import LlmCall
from ai.visit_coordinator import constants
from ai.visit_coordinator.agent import run_coordination
from ai.visit_coordinator.message_turn import Action
from ai.visit_coordinator.tools import TOOLS_BY_NAME
from investigator.models import Incident
from visit_coordinator.models import ModelCall, NeighborMessage, ToolCall, Visit
from visit_coordinator.slots import parse_slot

SCHEDULED_SLOT = "2027-01-14T10:00"
FREE_SLOT = "2027-01-18T10:00"


def build_response(content, stop_reason):
    return Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=constants.MODEL,
        content=content,
        stop_reason=stop_reason,
        usage=Usage(input_tokens=10, output_tokens=5),
    )


def build_tool_response(name, arguments, block_id="toolu_1"):
    block = ToolUseBlock(type="tool_use", id=block_id, name=name, input=arguments)
    return build_response([block], "tool_use")


def build_client(*responses):
    client = Mock()
    client.messages.create.side_effect = responses
    return client


def receive_message(text, visit=None):
    visit = visit or Visit.objects.create(scheduled_slot=parse_slot(SCHEDULED_SLOT))
    return NeighborMessage.objects.create(visit=visit, text=text)


def read_sent_conversation(client):
    return client.messages.create.call_args.kwargs["messages"]


@pytest.mark.django_db
def test_an_action_ends_the_loop_with_a_single_model_call():
    client = build_client(build_tool_response("confirm_visit", {"received_by_neighbor": True}))

    outcome = run_coordination(client, receive_message("si"), [FREE_SLOT])

    assert outcome.action == Action.CONFIRM_VISIT
    assert client.messages.create.call_count == 1
    offered = [tool["name"] for tool in client.messages.create.call_args.kwargs["tools"]]
    assert offered == list(TOOLS_BY_NAME)


@pytest.mark.django_db
def test_the_model_reads_the_slots_and_then_offers_one():
    client = build_client(
        build_tool_response("get_plumber_slots", {}),
        build_tool_response("request_other_time", {"slot": FREE_SLOT}, "toolu_2"),
    )

    outcome = run_coordination(client, receive_message("no puedo"), [FREE_SLOT])

    assert outcome.slot == FREE_SLOT
    slots_result = read_sent_conversation(client)[2]["content"][0]
    assert json.loads(slots_result["content"]) == [FREE_SLOT]
    assert [call.stop_reason for call in ModelCall.objects.all()] == ["tool_use", "tool_use"]


@pytest.mark.django_db
def test_a_refused_tool_goes_back_to_the_model_as_an_error():
    client = build_client(
        build_tool_response("confirm_visit", {"received_by_neighbor": False}),
        build_tool_response("ask_receiver_age", {}, "toolu_2"),
    )

    outcome = run_coordination(client, receive_message("puede estar mi hija"), [FREE_SLOT])

    assert outcome.action == Action.ASK_RECEIVER_AGE
    assert read_sent_conversation(client)[2]["content"][0]["is_error"] is True


@pytest.mark.django_db
def test_a_message_without_an_action_goes_to_the_administration():
    client = build_client(build_response([TextBlock(type="text", text="Hola")], "end_turn"))

    outcome = run_coordination(client, receive_message("jaja"), [FREE_SLOT])

    assert outcome.action == Action.ESCALATE_TO_ADMINISTRATION
    assert "end_turn" in ToolCall.objects.get().arguments["reason"]


@pytest.mark.django_db
def test_the_loop_stops_at_the_call_limit():
    client = build_client(*[build_tool_response("get_plumber_slots", {})] * constants.MAX_MODEL_CALLS)

    outcome = run_coordination(client, receive_message("mmm"), [FREE_SLOT])

    assert outcome.action == Action.ESCALATE_TO_ADMINISTRATION
    assert client.messages.create.call_count == constants.MAX_MODEL_CALLS


@pytest.mark.django_db
def test_the_model_is_told_what_happened_before():
    first_message = receive_message("puede el lunes?")
    run_coordination(
        build_client(build_tool_response("request_other_time", {"slot": FREE_SLOT})),
        first_message,
        [FREE_SLOT],
    )
    client = build_client(build_tool_response("confirm_visit", {"received_by_neighbor": True}))

    outcome = run_coordination(client, receive_message("si", first_message.visit), [FREE_SLOT])

    sent = json.loads(read_sent_conversation(client)[0]["content"])
    assert sent["proposed_slot"] == FREE_SLOT
    assert sent["earlier_messages"] == [
        {
            "neighbor_message": "puede el lunes?",
            "action": {"action": "request_other_time", "slot": FREE_SLOT, "reason": None},
        }
    ]
    assert outcome.slot == FREE_SLOT


@pytest.mark.django_db
def test_each_call_of_the_loop_is_recorded_against_the_incident_of_the_visit():
    incident = Incident.objects.create(reporting_unit="3B", description="El techo del baño gotea.")
    visit = Visit.objects.create(incident=incident, scheduled_slot=parse_slot(SCHEDULED_SLOT))
    message = NeighborMessage.objects.create(visit=visit, text="no puedo")
    client = build_client(
        build_tool_response("get_plumber_slots", {}),
        build_tool_response("request_other_time", {"slot": FREE_SLOT}, "toolu_2"),
    )

    run_coordination(client, message, [FREE_SLOT])

    recorded = [(call.component, call.incident, call.input_tokens) for call in LlmCall.objects.all()]
    assert recorded == [("visit_coordinator", incident, 10)] * 2
