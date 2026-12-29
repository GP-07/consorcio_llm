import re
from unittest.mock import Mock

import anthropic
import pytest
from anthropic.types import Message, TextBlock, Usage
from django.core.management import call_command

from ai.investigator import constants as ai_constants
from ai.investigator.schema import Cause, InvestigationFindings
from incident_workflow.models import IncidentWorkflow
from incident_workflow.stages import Stage
from investigator import constants as investigator_constants
from investigator.models import Incident, Investigation, PlumberReport
from portal import constants
from visit_coordinator.models import NeighborMessage, ToolCall, Visit


NEW_INSPECTION_DATA = {
    "decide-choice": "new_inspection",
    "decide-unit": "4B",
    "decide-slot": "2027-01-20T09:30",
    "decide-instructions": "Por qué falló el desagüe.",
}


@pytest.fixture
def demo(db):
    call_command("load_demo_incidents")
    names = ("reply", "payment", "acceptance", "reported", "decision", "verification")
    return dict(zip(names, IncidentWorkflow.objects.order_by("id"), strict=True))


def build_url(workflow, action=""):
    return f"/administration/incidents/{workflow.incident_id}/{action}"


def read_pending(client):
    return {item["incident"].id: item["pending"] for item in client.get("/administration/").context["pending"]}


def read_stage(workflow):
    workflow.refresh_from_db()
    return workflow.stage


def escalate_a_message(workflow):
    message = NeighborMessage.objects.create(visit=workflow.incident.visits.get(), text="es un chiste?")
    ToolCall.objects.create(
        message=message,
        name="escalate_to_administration",
        arguments={},
        result={"action": "escalate_to_administration", "slot": None, "reason": "Parece enojado."},
    )


def test_only_what_needs_the_administration_is_highlighted(client, demo):
    assert read_pending(client) == {
        demo["reported"].incident_id: constants.PENDING_SCHEDULE,
        demo["decision"].incident_id: constants.PENDING_BY_STAGE[Stage.AWAITING_DECISION],
        demo["verification"].incident_id: constants.PENDING_BY_STAGE[Stage.VERIFYING_PAYMENT],
    }


def test_the_list_does_not_query_once_per_incident(client, demo, django_assert_max_num_queries):
    call_command("load_demo_incidents")

    with django_assert_max_num_queries(6):
        client.get("/administration/")


def test_a_derived_message_is_highlighted_with_its_reason(client, demo):
    escalate_a_message(demo["reply"])

    assert read_pending(client)[demo["reply"].incident_id] == constants.PENDING_MESSAGE
    assert "Parece enojado." in client.get(build_url(demo["reply"])).content.decode()


def test_confirming_the_payment_opens_the_repair_visit(client, demo):
    client.post(build_url(demo["verification"], "actions/register_payment/"))

    assert read_stage(demo["verification"]) == Stage.SCHEDULING_REPAIR
    assert demo["verification"].paid_at is not None
    assert Visit.objects.get(incident=demo["verification"].incident).unit == "4B"
    page = client.get(f"/units/4B/incidents/{demo['verification'].incident_id}/").content.decode()
    assert constants.WAITING_YOUR_REPLY in page


def test_a_payment_not_received_goes_back_to_the_payer(client, demo):
    client.post(build_url(demo["verification"], "actions/reject_payment/"))

    assert read_stage(demo["verification"]) == Stage.AWAITING_PAYMENT
    page = client.get(f"/units/4B/incidents/{demo['verification'].incident_id}/").content.decode()
    assert constants.WAITING_PAYMENT_NOT_RECEIVED in page


def test_scheduling_a_visit_asks_the_neighbor(client, demo):
    data = {"schedule_visit-unit": "4b", "schedule_visit-slot": "2027-01-20T09:30"}

    client.post(build_url(demo["reported"], "visit/"), data)

    assert read_stage(demo["reported"]) == Stage.SCHEDULING_INSPECTION
    page = client.get(f"/units/4B/incidents/{demo['reported'].incident_id}/").content.decode()
    assert "el miércoles 20 de enero a las 09:30" in page


def test_a_new_inspection_can_be_asked_instead_of_deciding(client, demo):
    client.post(build_url(demo["decision"], "decide/"), NEW_INSPECTION_DATA)

    assert read_stage(demo["decision"]) == Stage.SCHEDULING_INSPECTION
    assert demo["decision"].responsible == ""
    visit = Visit.objects.get(incident=demo["decision"].incident)
    assert visit.plumber_instructions == "Por qué falló el desagüe."


def test_the_report_is_saved_and_waits_for_a_decision(client, demo):
    client.post(build_url(demo["reply"], "actions/confirm_visit/"))
    data = {"load_report-inspected_unit": "5C", "load_report-findings": "Caño picado."}

    client.post(build_url(demo["reply"], "report/"), data)

    assert read_stage(demo["reply"]) == Stage.AWAITING_DECISION
    assert PlumberReport.objects.get(incident=demo["reply"].incident).inspected_unit == "5C"
    assert demo["reply"].involved_units.filter(unit="5C").exists()


def test_approving_an_owner_needs_the_unit(client, demo):
    data = {"decide-choice": "unit_owner", "decide-responsible_unit": ""}

    response = client.post(build_url(demo["decision"], "decide/"), data)

    assert constants.RESPONSIBLE_UNIT_MISSING in response.content.decode()
    assert read_stage(demo["decision"]) == Stage.AWAITING_DECISION


def test_what_the_choice_hides_neither_counts_nor_stops_the_form(client, demo):
    data = {"decide-choice": "building", "decide-responsible_unit": "4B", "decide-slot": "mañana"}

    client.post(build_url(demo["decision"], "decide/"), data)

    assert read_stage(demo["decision"]) == Stage.AWAITING_PAYMENT
    assert demo["decision"].responsible_unit == ""
    assert read_pending(client)[demo["decision"].incident_id] == constants.PENDING_PAYMENT


def test_an_action_that_does_not_belong_to_the_stage_is_refused(client, demo):
    assert client.post(build_url(demo["reported"], "actions/register_payment/")).status_code == 403
    assert client.post(build_url(demo["reported"], "actions/approve/")).status_code == 403
    assert client.post(build_url(demo["reported"], "decide/")).status_code == 403
    assert read_stage(demo["reported"]) == Stage.REPORTED


def test_every_stage_of_the_demo_can_be_opened(client, demo):
    for workflow in demo.values():
        assert client.get(build_url(workflow)).status_code == 200


def use_investigator(monkeypatch, cause, owner_unit=None):
    monkeypatch.setenv(investigator_constants.BUILDING_COMPLETION_DATE_VARIABLE, "2020-01-01")
    findings = InvestigationFindings(
        cause=cause,
        owner_unit=owner_unit,
        explanation="El desagüe de la ducha pierde.",
        evidence=["Gotea sobre el techo del 3B."],
        missing_information=["Por qué falló el desagüe."],
    )
    model = Mock()
    model.messages.create.return_value = Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=ai_constants.MODEL,
        content=[TextBlock(type="text", text=findings.model_dump_json())],
        stop_reason="end_turn",
        usage=Usage(input_tokens=700, output_tokens=90),
    )
    monkeypatch.setattr(anthropic, "Anthropic", Mock(return_value=model))
    return model


def read_decision_choice(client, workflow):
    form = client.get(build_url(workflow)).context["decision_form"]
    return form["choice"].value(), form["responsible_unit"].value()


def test_the_proposal_is_kept_and_starts_the_form_without_deciding(client, demo, monkeypatch):
    use_investigator(monkeypatch, Cause.OWNER_MODIFICATION_OR_MISUSE, "4B")

    client.post(build_url(demo["decision"], "investigate/"))

    investigation = Investigation.objects.get()
    assert (investigation.proposed_responsible, investigation.proposed_unit) == ("unit_owner", "4B")
    assert (investigation.input_tokens, investigation.output_tokens) == (700, 90)
    assert read_decision_choice(client, demo["decision"]) == ("unit_owner", "4B")
    assert read_stage(demo["decision"]) == Stage.AWAITING_DECISION


def test_without_enough_information_another_inspection_comes_chosen(client, demo, monkeypatch):
    assert read_decision_choice(client, demo["decision"]) == (None, None)
    use_investigator(monkeypatch, Cause.UNKNOWN)

    client.post(build_url(demo["decision"], "investigate/"))

    assert read_decision_choice(client, demo["decision"]) == (constants.NEW_INSPECTION, None)
    response = client.get(build_url(demo["decision"]))
    assert constants.PROPOSAL_INSUFFICIENT in response.content.decode()
    assert response.context["decision_form"]["instructions"].value() == "Por qué falló el desagüe."


def test_neighbors_learn_nothing_from_a_proposal(client, demo, monkeypatch):
    urls = [f"/units/{unit}/incidents/{demo['decision'].incident_id}/" for unit in ("3B", "4B")]
    before = [client.get(url).content.decode() for url in urls]
    use_investigator(monkeypatch, Cause.OWNER_MODIFICATION_OR_MISUSE, "4B")

    client.post(build_url(demo["decision"], "investigate/"))

    assert [client.get(url).content.decode() for url in urls] == before


def test_the_same_report_is_not_investigated_twice(client, demo, monkeypatch):
    model = use_investigator(monkeypatch, Cause.CONSTRUCTION_DEFECT)
    client.post(build_url(demo["decision"], "investigate/"))

    response = client.post(build_url(demo["decision"], "investigate/"))

    assert response.status_code == 403
    assert model.messages.create.call_count == 1
    assert Investigation.objects.get().proposed_responsible == "builder"


def test_a_new_report_leaves_the_old_proposal_behind(client, demo, monkeypatch):
    use_investigator(monkeypatch, Cause.CONSTRUCTION_DEFECT)
    client.post(build_url(demo["decision"], "investigate/"))
    client.post(build_url(demo["decision"], "decide/"), NEW_INSPECTION_DATA)
    client.post(build_url(demo["decision"], "actions/confirm_visit/"))
    report_data = {"load_report-inspected_unit": "4B", "load_report-findings": "Era otra cosa."}

    client.post(build_url(demo["decision"], "report/"), report_data)

    context = client.get(build_url(demo["decision"])).context
    assert context["proposal"] is None
    assert "investigate" in context["allowed"]


def test_a_failed_investigation_is_told_and_can_be_retried(client, demo, monkeypatch):
    model = use_investigator(monkeypatch, Cause.UNKNOWN)
    model.messages.create.side_effect = anthropic.APIConnectionError(request=Mock())

    response = client.post(build_url(demo["decision"], "investigate/"), follow=True)

    assert constants.INVESTIGATION_FAILED in response.content.decode()
    assert "investigate" in response.context["allowed"]
    assert not Investigation.objects.exists()


def test_the_model_is_not_called_without_the_age_of_the_building(client, demo, monkeypatch):
    model = use_investigator(monkeypatch, Cause.UNKNOWN)
    monkeypatch.delenv(investigator_constants.BUILDING_COMPLETION_DATE_VARIABLE)

    response = client.post(build_url(demo["decision"], "investigate/"), follow=True)

    assert constants.INVESTIGATION_UNCONFIGURED in response.content.decode()
    model.messages.create.assert_not_called()


def test_a_new_inspection_needs_a_turn(client, demo):
    data = NEW_INSPECTION_DATA | {"decide-slot": ""}

    response = client.post(build_url(demo["decision"], "decide/"), data)

    assert constants.VISIT_SLOT_MISSING in response.content.decode()
    assert read_stage(demo["decision"]) == Stage.AWAITING_DECISION


def test_another_turn_keeps_what_the_plumber_has_to_check(client, demo):
    client.post(build_url(demo["decision"], "decide/"), NEW_INSPECTION_DATA)
    visit_data = {"schedule_visit-unit": "4B", "schedule_visit-slot": "2027-01-22T09:30"}

    client.post(build_url(demo["decision"], "visit/"), visit_data)

    latest = Visit.objects.filter(incident=demo["decision"].incident).latest("id")
    assert latest.plumber_instructions == "Por qué falló el desagüe."


def test_neighbors_do_not_see_what_the_plumber_has_to_check(client, demo):
    client.post(build_url(demo["decision"], "decide/"), NEW_INSPECTION_DATA)

    for unit in ("3B", "4B"):
        page = client.get(f"/units/{unit}/incidents/{demo['decision'].incident_id}/").content.decode()
        assert "desagüe" not in page


def test_the_browser_sends_the_values_the_server_expects(client, demo, monkeypatch):
    use_investigator(monkeypatch, Cause.OWNER_MODIFICATION_OR_MISUSE, "4B")
    client.post(build_url(demo["decision"], "investigate/"))

    page = client.get(build_url(demo["decision"])).content.decode()

    assert re.findall(r'<option value="([^"]*)"', page) == [
        "",
        "unit_owner",
        "building",
        "builder",
        "new_inspection",
    ]
    assert '<option value="unit_owner" selected>' in page


def test_the_administration_sees_what_the_investigator_was_told(client, demo, monkeypatch):
    other = Incident.objects.create(reporting_unit="4B", description="Otro.")
    PlumberReport.objects.create(incident=other, inspected_unit="4B", findings="Se cambió la flor de la ducha.")
    use_investigator(monkeypatch, Cause.UNKNOWN)

    client.post(build_url(demo["decision"], "investigate/"))

    sent = Investigation.objects.get().model_input
    assert [report["findings"] for report in sent["reports_of_other_incidents"]] == [
        "Se cambió la flor de la ducha."
    ]
    page = client.get(build_url(demo["decision"])).content.decode()
    assert "Se cambió la flor de la ducha." in page
