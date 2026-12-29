from unittest.mock import Mock

import anthropic
import pytest
from anthropic.types import Message, ToolUseBlock, Usage
from django.core.management import call_command

from ai.visit_coordinator import constants as visit_constants
from incident_workflow.models import IncidentWorkflow
from incident_workflow.stages import Event, Stage
from incident_workflow.state_machine import apply_event, approve_responsible, open_workflow
from investigator.liability import ResponsibleParty
from investigator.models import Incident
from portal import constants
from visit_coordinator.models import NeighborMessage, Visit


@pytest.fixture
def demo(db):
    call_command("load_demo_incidents")
    names = ("reply", "payment", "acceptance", "reported", "decision", "verification")
    return dict(zip(names, IncidentWorkflow.objects.order_by("id"), strict=True))


def build_url(unit, workflow, action=""):
    return f"/units/{unit}/incidents/{workflow.incident_id}/{action}"


def read_page(client, unit, workflow):
    return client.get(build_url(unit, workflow)).content.decode()


def use_model(monkeypatch, name, arguments):
    model = Mock()
    model.messages.create.return_value = Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=visit_constants.MODEL,
        content=[ToolUseBlock(type="tool_use", id="toolu_1", name=name, input=arguments)],
        stop_reason="tool_use",
        usage=Usage(input_tokens=10, output_tokens=5),
    )
    monkeypatch.setattr(anthropic, "Anthropic", Mock(return_value=model))
    return model


def test_a_unit_outside_the_incident_does_not_find_it(client, demo):
    assert client.get(build_url("1A", demo["reply"])).status_code == 404
    assert constants.DEMO_LEAK not in client.get("/units/1A/").content.decode()


def test_who_pays_is_only_told_to_who_pays_before_the_payment(client, demo):
    payer_page = read_page(client, "4B", demo["payment"])
    affected_page = read_page(client, "3B", demo["payment"])

    assert constants.WAITING_YOUR_PAYMENT in payer_page
    assert constants.RESPONSIBLE_NOT_INFORMED in affected_page
    assert "El propietario del 4B" not in affected_page


def test_after_the_payment_the_affected_unit_sees_who_paid(client, demo):
    apply_event(demo["payment"], Event.REGISTER_PAYMENT)

    assert "El propietario del 4B" in read_page(client, "3B", demo["payment"])


def test_the_reply_goes_to_the_agent_and_a_confirmation_moves_the_incident(client, demo, monkeypatch):
    use_model(monkeypatch, "confirm_visit", {"received_by_neighbor": True})

    response = client.post(build_url("3B", demo["reply"], "reply/"), {"text": "si"}, follow=True)

    demo["reply"].refresh_from_db()
    assert demo["reply"].stage == Stage.INSPECTION_CONFIRMED
    page = response.content.decode()
    assert "Listo, confirmamos la visita para el jueves 14 de enero a las 10:00." in page


def test_only_the_neighbor_being_asked_can_answer_or_read_the_messages(client, demo, monkeypatch):
    model = use_model(monkeypatch, "wait_for_confirmation", {})
    client.post(build_url("3B", demo["reply"], "reply/"), {"text": "despues te aviso"})

    response = client.post(build_url("4B", demo["reply"], "reply/"), {"text": "si"})

    assert response.status_code == 403
    assert model.messages.create.call_count == 1
    assert "despues te aviso" not in read_page(client, "4B", demo["reply"])


def test_a_long_message_is_cut_before_it_reaches_the_model(client, demo, monkeypatch):
    use_model(monkeypatch, "wait_for_confirmation", {})

    client.post(build_url("3B", demo["reply"], "reply/"), {"text": "a" * 2000})

    assert len(NeighborMessage.objects.get().text) == constants.MAX_MESSAGE_LENGTH


def test_the_reporting_unit_gives_its_conformity(client, demo):
    client.post(build_url("3B", demo["acceptance"], "accept/"))

    demo["acceptance"].refresh_from_db()
    assert demo["acceptance"].stage == Stage.CLOSED


def test_who_pays_can_disagree_and_nobody_else(client, demo):
    assert client.post(build_url("3B", demo["payment"], "disagree/")).status_code == 403

    client.post(build_url("4B", demo["payment"], "disagree/"))

    demo["payment"].refresh_from_db()
    assert demo["payment"].stage == Stage.TO_ASSEMBLY
    assert constants.STAGES_OUT_OF_THE_PATH[Stage.TO_ASSEMBLY] in read_page(client, "3B", demo["payment"])


def test_the_actions_only_accept_a_post(client, demo):
    assert client.get(build_url("3B", demo["acceptance"], "accept/")).status_code == 405


def create_incident_awaiting_decision():
    incident = Incident.objects.create(reporting_unit="3B", description="Gotea.")
    workflow = open_workflow(incident, involved_units=("4B",))
    for event in (Event.START_SCHEDULING, Event.CONFIRM_VISIT, Event.RECEIVE_REPORT):
        workflow = apply_event(workflow, event)
    return workflow


def test_an_approval_does_not_change_what_the_affected_unit_sees(client, db):
    workflow = create_incident_awaiting_decision()
    before = read_page(client, "3B", workflow)

    approve_responsible(workflow, ResponsibleParty.UNIT_OWNER, "4B")

    assert read_page(client, "3B", workflow) == before


def test_when_the_building_pays_the_affected_unit_sees_the_payment_step(client, db):
    workflow = create_incident_awaiting_decision()

    approve_responsible(workflow, ResponsibleParty.BUILDING)

    page = read_page(client, "3B", workflow)
    assert "El consorcio" in page
    assert constants.WAITING_BY_STAGE[Stage.AWAITING_PAYMENT] in page


def test_a_disagreement_before_the_payment_does_not_show_the_payment_step(client, demo):
    apply_event(demo["payment"], Event.DISAGREE)

    page = read_page(client, "3B", demo["payment"])

    assert constants.STAGES_OUT_OF_THE_PATH[Stage.TO_ASSEMBLY] in page
    assert "Pago" not in page


def test_saying_it_was_paid_is_not_enough_to_schedule_the_repair(client, demo):
    affected_page = read_page(client, "3B", demo["payment"])

    client.post(build_url("4B", demo["payment"], "pay/"))

    demo["payment"].refresh_from_db()
    assert demo["payment"].stage == Stage.VERIFYING_PAYMENT
    assert demo["payment"].paid_at is None
    assert not Visit.objects.filter(incident=demo["payment"].incident).exists()
    assert read_page(client, "3B", demo["payment"]) == affected_page


def test_nobody_else_can_say_it_was_paid(client, demo):
    assert client.post(build_url("3B", demo["payment"], "pay/")).status_code == 403

    demo["payment"].refresh_from_db()
    assert demo["payment"].stage == Stage.AWAITING_PAYMENT
