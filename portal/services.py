"""What the screens can do to an incident: each function keeps it and its stage consistent."""

from datetime import datetime

from django.db import transaction

from ai.visit_coordinator.agent import run_coordination
from ai.visit_coordinator.message_turn import Action
from incident_workflow.models import IncidentWorkflow
from incident_workflow.stages import Event, Stage
from incident_workflow.state_machine import add_involved_unit, apply_event, approve_responsible
from investigator.investigations import find_latest_report, record_investigation
from investigator.liability import ResponsibleParty
from investigator.models import PlumberReport
from portal import constants
from visit_coordinator import constants as visit_constants
from visit_coordinator.models import NeighborMessage, Visit
from visit_coordinator.slots import parse_slot


def answer_neighbor(client, workflow: IncidentWorkflow, visit: Visit, text: str) -> None:
    message = NeighborMessage.objects.create(visit=visit, text=text)
    # The free slots are sample data until there is a real agenda.
    outcome = run_coordination(client, message, visit_constants.SAMPLE_AVAILABLE_SLOTS)
    if outcome.action == Action.CONFIRM_VISIT:
        apply_event(workflow, Event.CONFIRM_VISIT)


def move_incident(workflow: IncidentWorkflow, event: Event, note: str) -> None:
    with transaction.atomic():
        moved = apply_event(workflow, event, note)
        # Once it is paid, the visit for the repair has to be agreed.
        if event == Event.REGISTER_PAYMENT:
            create_repair_visit(moved)


def create_repair_visit(workflow: IncidentWorkflow) -> Visit:
    # The slot is sample data until there is a real agenda.
    return Visit.objects.create(
        incident=workflow.incident,
        unit=read_repair_unit(workflow),
        scheduled_slot=parse_slot(constants.SAMPLE_REPAIR_SLOT),
    )


def read_repair_unit(workflow: IncidentWorkflow) -> str:
    """Where the plumber found the fault; without a report, the unit that pays."""
    report = find_latest_report(workflow.incident)
    if report:
        return report.inspected_unit
    return workflow.responsible_unit or workflow.incident.reporting_unit



def schedule_visit(workflow: IncidentWorkflow, unit: str, slot: datetime, instructions: str = "") -> None:
    with transaction.atomic():
        previous = workflow.incident.visits.order_by("-id").first()
        # Another turn for the same visit keeps what the plumber was asked to check.
        if workflow.stage in constants.SCHEDULING_STAGES and previous:
            instructions = instructions or previous.plumber_instructions
        if workflow.stage in constants.EVENTS_BEFORE_A_VISIT:
            apply_event(workflow, constants.EVENTS_BEFORE_A_VISIT[workflow.stage], note="Administration")
        add_involved_unit(workflow, unit)
        Visit.objects.create(
            incident=workflow.incident, unit=unit, scheduled_slot=slot, plumber_instructions=instructions
        )


def load_report(workflow: IncidentWorkflow, inspected_unit: str, findings: str) -> None:
    with transaction.atomic():
        apply_event(workflow, Event.RECEIVE_REPORT, note="Administration")
        add_involved_unit(workflow, inspected_unit)
        PlumberReport.objects.create(incident=workflow.incident, inspected_unit=inspected_unit, findings=findings)


def decide(
    workflow: IncidentWorkflow,
    choice: str,
    responsible_unit: str,
    unit: str,
    slot: datetime | None,
    instructions: str,
) -> None:
    if choice == constants.NEW_INSPECTION:
        schedule_visit(workflow, unit, slot, instructions)
        return
    responsible = ResponsibleParty(choice)
    owner_unit = responsible_unit if responsible == ResponsibleParty.UNIT_OWNER else None
    approve_responsible(workflow, responsible, owner_unit, note="Administration")


def investigate(client, workflow: IncidentWorkflow) -> None:
    # It does not move the incident: the administration still has to decide.
    units = [involved.unit for involved in workflow.involved_units.all()]
    record_investigation(client, find_latest_report(workflow.incident), units)
