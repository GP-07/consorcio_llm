import json

import pytest

from ai.visit_coordinator.evals.constants import CASES_PATH
from ai.visit_coordinator.exceptions import ActionAlreadyTaken, ReceiverNotAdult, SlotNotAvailable
from ai.visit_coordinator.message_turn import Action, MessageTurn, VisitOutcome
from ai.visit_coordinator.tools import (
    TOOLS_BY_NAME,
    ConfirmVisit,
    RequestOtherTime,
    WaitForConfirmation,
)

SCHEDULED_SLOT = "2027-01-14T10:00"
FREE_SLOT = "2027-01-18T10:00"


def build_turn():
    return MessageTurn(scheduled_slot=SCHEDULED_SLOT, available_slots=[FREE_SLOT])


def test_the_neighbor_confirms_the_scheduled_slot():
    turn = build_turn()

    ConfirmVisit(received_by_neighbor=True).run(turn)

    assert turn.outcome == VisitOutcome(Action.CONFIRM_VISIT, slot=SCHEDULED_SLOT)


def test_another_person_of_age_can_receive_the_plumber():
    turn = build_turn()

    ConfirmVisit(received_by_neighbor=False, receiver_age=18).run(turn)

    assert turn.outcome == VisitOutcome(Action.CONFIRM_VISIT, slot=SCHEDULED_SLOT)


@pytest.mark.parametrize("receiver_age", [None, 17])
def test_the_visit_is_not_confirmed_without_an_adult_receiver(receiver_age):
    turn = build_turn()

    with pytest.raises(ReceiverNotAdult):
        ConfirmVisit(received_by_neighbor=False, receiver_age=receiver_age).run(turn)

    assert turn.outcome is None


def test_only_a_free_slot_can_be_proposed():
    turn = build_turn()

    with pytest.raises(SlotNotAvailable):
        RequestOtherTime(slot="2027-01-19T10:00").run(turn)

    assert turn.outcome is None


def test_proposing_a_free_slot_records_it():
    turn = build_turn()

    RequestOtherTime(slot=FREE_SLOT).run(turn)

    assert turn.outcome == VisitOutcome(Action.REQUEST_OTHER_TIME, slot=FREE_SLOT)


def test_a_message_gets_a_single_action():
    turn = build_turn()
    WaitForConfirmation().run(turn)

    with pytest.raises(ActionAlreadyTaken):
        ConfirmVisit(received_by_neighbor=True).run(turn)

    assert turn.outcome == VisitOutcome(Action.WAIT_FOR_CONFIRMATION)


def test_every_expected_action_in_the_eval_cases_exists():
    cases = json.loads(CASES_PATH.read_text())

    assert {case["expected_action"] for case in cases} <= set(TOOLS_BY_NAME)
