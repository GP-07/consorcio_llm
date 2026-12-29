import pytest

from ai.visit_coordinator.message_turn import Action
from ai.visit_coordinator.tool_execution import build_message_turn, execute_tool_call
from visit_coordinator.models import NeighborMessage, ToolCall, Visit
from visit_coordinator.slots import format_slot, parse_slot

SCHEDULED_SLOT = "2027-01-14T10:00"
FREE_SLOT = "2027-01-18T10:00"


def create_visit():
    return Visit.objects.create(scheduled_slot=parse_slot(SCHEDULED_SLOT))


def receive_message(visit, text):
    message = NeighborMessage.objects.create(visit=visit, text=text)
    return message, build_message_turn(visit, [FREE_SLOT])


def read_trace(visit):
    visit.refresh_from_db()
    return [
        (message.text, [(call.name, call.error) for call in message.tool_calls.all()])
        for message in visit.messages.all()
    ]


@pytest.mark.django_db
def test_a_yes_to_the_offered_turn_confirms_that_turn_and_leaves_the_whole_chain():
    visit = create_visit()
    message, turn = receive_message(visit, "puede venir el lunes 18?")
    execute_tool_call(message, turn, "get_plumber_slots", {})
    execute_tool_call(message, turn, "request_other_time", {"slot": FREE_SLOT})

    message, turn = receive_message(visit, "si")
    execute_tool_call(message, turn, "confirm_visit", {"received_by_neighbor": True})

    assert read_trace(visit) == [
        ("puede venir el lunes 18?", [("get_plumber_slots", ""), ("request_other_time", "")]),
        ("si", [("confirm_visit", "")]),
    ]
    assert format_slot(visit.scheduled_slot) == FREE_SLOT
    assert visit.proposed_slot is None


@pytest.mark.django_db
def test_each_call_keeps_its_arguments_and_result():
    message, turn = receive_message(create_visit(), "no")

    execute_tool_call(message, turn, "request_other_time", {"slot": FREE_SLOT})

    call = ToolCall.objects.get()
    assert call.arguments == {"slot": FREE_SLOT}
    assert call.result == {"action": Action.REQUEST_OTHER_TIME.value, "slot": FREE_SLOT, "reason": None}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "name, arguments",
    [
        ("request_other_time", {"slot": "2027-01-19T10:00"}),
        ("request_other_time", {"day": "lunes"}),
        ("confirm_visit", {"received_by_neighbor": "false"}),
        ("cancel_visit", {}),
    ],
)
def test_a_refused_call_is_recorded_and_changes_nothing(name, arguments):
    visit = create_visit()
    message, turn = receive_message(visit, "puede venir otro día?")

    execute_tool_call(message, turn, name, arguments)

    call = ToolCall.objects.get()
    assert call.error
    assert call.result is None
    assert turn.outcome is None
    visit.refresh_from_db()
    assert visit.proposed_slot is None
