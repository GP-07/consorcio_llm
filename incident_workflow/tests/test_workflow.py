import pytest

from incident_workflow import constants
from incident_workflow.exceptions import ResponsibleNotDetermined, TransitionNotAllowed
from incident_workflow.stages import Event, Stage
from incident_workflow.state_machine import apply_event, approve_responsible, open_workflow
from incident_workflow.visibility import (
    ApprovedResponsible,
    can_see_incident,
    read_visible_responsible,
)
from investigator.liability import ResponsibleParty
from investigator.models import Incident

REPORTING_UNIT = "3B"
INVOLVED_UNIT = "4B"
OTHER_UNIT = "1A"
EVENTS_UP_TO_DECISION = (Event.START_SCHEDULING, Event.CONFIRM_VISIT, Event.RECEIVE_REPORT)
EVENTS_AFTER_PAYMENT = (Event.CONFIRM_VISIT, Event.COMPLETE_REPAIR, Event.ACCEPT_REPAIR)


def create_workflow():
    incident = Incident.objects.create(reporting_unit=REPORTING_UNIT, description="El techo gotea.")
    return open_workflow(incident, involved_units=(INVOLVED_UNIT,))


def apply_events(workflow, events):
    for event in events:
        workflow = apply_event(workflow, event)
    return workflow


def create_approved_workflow(responsible=ResponsibleParty.UNIT_OWNER, unit=INVOLVED_UNIT):
    workflow = apply_events(create_workflow(), EVENTS_UP_TO_DECISION)
    return approve_responsible(workflow, responsible, unit)


@pytest.mark.django_db
def test_an_incident_goes_from_the_report_to_closed_leaving_its_history():
    workflow = apply_event(create_approved_workflow(), Event.REGISTER_PAYMENT)

    workflow = apply_events(workflow, EVENTS_AFTER_PAYMENT)

    assert workflow.stage == Stage.CLOSED
    stages = [change.to_stage for change in workflow.changes.all()]
    assert stages == [
        Stage.SCHEDULING_INSPECTION,
        Stage.INSPECTION_CONFIRMED,
        Stage.AWAITING_DECISION,
        Stage.AWAITING_PAYMENT,
        Stage.SCHEDULING_REPAIR,
        Stage.REPAIR_CONFIRMED,
        Stage.AWAITING_ACCEPTANCE,
        Stage.CLOSED,
    ]


@pytest.mark.django_db
def test_a_move_that_does_not_exist_changes_nothing():
    workflow = create_workflow()

    with pytest.raises(TransitionNotAllowed):
        apply_event(workflow, Event.REGISTER_PAYMENT)

    workflow.refresh_from_db()
    assert workflow.stage == Stage.REPORTED
    assert not workflow.changes.exists()


@pytest.mark.django_db
def test_an_incident_is_not_approved_twice():
    workflow = apply_events(create_workflow(), EVENTS_UP_TO_DECISION)
    approve_responsible(workflow, ResponsibleParty.BUILDING)

    # The same object as before the first approval, as a second request would hold it.
    with pytest.raises(TransitionNotAllowed):
        approve_responsible(workflow, ResponsibleParty.BUILDER)


@pytest.mark.django_db
def test_approving_cannot_skip_its_data():
    workflow = apply_events(create_workflow(), EVENTS_UP_TO_DECISION)

    with pytest.raises(TransitionNotAllowed):
        apply_event(workflow, Event.APPROVE_RESPONSIBLE)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "responsible, unit",
    [
        (ResponsibleParty.INSUFFICIENT_INFORMATION, None),
        (ResponsibleParty.UNIT_OWNER, None),
        (ResponsibleParty.BUILDING, INVOLVED_UNIT),
    ],
)
def test_only_a_determined_responsible_is_approved(responsible, unit):
    workflow = apply_events(create_workflow(), EVENTS_UP_TO_DECISION)

    with pytest.raises(ResponsibleNotDetermined):
        approve_responsible(workflow, responsible, unit)


@pytest.mark.django_db
def test_the_reporting_and_involved_units_see_the_incident_from_the_start():
    workflow = create_workflow()

    assert can_see_incident(workflow, REPORTING_UNIT)
    assert can_see_incident(workflow, INVOLVED_UNIT)
    assert not can_see_incident(workflow, OTHER_UNIT)


@pytest.mark.django_db
def test_before_the_payment_only_who_pays_sees_the_responsible():
    workflow = create_approved_workflow()

    assert read_visible_responsible(workflow, INVOLVED_UNIT) is not None
    assert read_visible_responsible(workflow, REPORTING_UNIT) is None


@pytest.mark.django_db
def test_after_the_payment_everyone_in_the_incident_sees_it():
    workflow = apply_event(create_approved_workflow(), Event.REGISTER_PAYMENT)

    expected = ApprovedResponsible(ResponsibleParty.UNIT_OWNER.value, INVOLVED_UNIT)
    assert read_visible_responsible(workflow, REPORTING_UNIT) == expected
    assert read_visible_responsible(workflow, OTHER_UNIT) is None


@pytest.mark.django_db
@pytest.mark.parametrize("responsible", [ResponsibleParty.BUILDING, ResponsibleParty.BUILDER])
def test_when_no_owner_pays_it_is_shown_as_soon_as_it_is_approved(responsible):
    workflow = create_approved_workflow(responsible, None)

    assert read_visible_responsible(workflow, REPORTING_UNIT) == ApprovedResponsible(responsible.value, "")
    assert read_visible_responsible(workflow, OTHER_UNIT) is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    "events_after_approval",
    [
        (),
        (Event.REGISTER_PAYMENT,),
        (Event.REGISTER_PAYMENT, Event.CONFIRM_VISIT, Event.COMPLETE_REPAIR),
    ],
)
def test_a_disagreement_sends_the_incident_to_the_assembly_for_good(events_after_approval):
    workflow = apply_events(create_approved_workflow(), events_after_approval)

    workflow = apply_event(workflow, Event.DISAGREE)

    assert workflow.stage == Stage.TO_ASSEMBLY
    assert not [event for stage, event in constants.TRANSITIONS if stage == workflow.stage]


@pytest.mark.django_db
def test_a_responsible_unit_that_was_not_involved_is_added():
    workflow = create_approved_workflow(unit=OTHER_UNIT)

    assert can_see_incident(workflow, OTHER_UNIT)


def test_every_stage_but_the_final_ones_has_a_way_out():
    stages_with_a_way_out = {stage for stage, _ in constants.TRANSITIONS}

    assert set(Stage) - stages_with_a_way_out == {Stage.CLOSED, Stage.UNRESOLVED, Stage.TO_ASSEMBLY}
