"""The only place that changes the stage of an incident.

Every function returns the updated workflow: the object passed in is not modified.
"""

from django.db import transaction
from django.utils import timezone

from incident_workflow import constants
from incident_workflow.exceptions import ResponsibleNotDetermined, TransitionNotAllowed
from incident_workflow.models import IncidentWorkflow, InvolvedUnit, StageChange
from incident_workflow.stages import Event
from investigator.liability import ResponsibleParty
from investigator.models import Incident


def open_workflow(incident: Incident, involved_units: tuple[str, ...] = ()) -> IncidentWorkflow:
    with transaction.atomic():
        workflow = IncidentWorkflow.objects.create(incident=incident)
        for unit in involved_units:
            add_involved_unit(workflow, unit)
    return workflow


def add_involved_unit(workflow: IncidentWorkflow, unit: str) -> None:
    if unit != workflow.incident.reporting_unit:
        InvolvedUnit.objects.get_or_create(workflow=workflow, unit=unit)


def apply_event(workflow: IncidentWorkflow, event: Event, note: str = "") -> IncidentWorkflow:
    if event == Event.APPROVE_RESPONSIBLE:
        raise TransitionNotAllowed(constants.EVENT_NEEDS_DATA_ERROR.format(event=event))
    with transaction.atomic():
        return move(workflow.pk, event, note)


def approve_responsible(
    workflow: IncidentWorkflow,
    responsible: ResponsibleParty,
    responsible_unit: str | None = None,
    note: str = "",
) -> IncidentWorkflow:
    is_owner = responsible == ResponsibleParty.UNIT_OWNER
    if responsible == ResponsibleParty.INSUFFICIENT_INFORMATION or is_owner != bool(responsible_unit):
        raise ResponsibleNotDetermined(constants.RESPONSIBLE_NOT_DETERMINED_ERROR)
    with transaction.atomic():
        approved = move(workflow.pk, Event.APPROVE_RESPONSIBLE, note)
        approved.responsible = responsible.value
        approved.responsible_unit = responsible_unit or ""
        approved.save(update_fields=["responsible", "responsible_unit"])
        if responsible_unit:
            add_involved_unit(approved, responsible_unit)
    return approved


def move(workflow_id: int, event: Event, note: str) -> IncidentWorkflow:
    """Must run inside a transaction."""
    # The row is locked: two requests at once cannot both move the same incident.
    workflow = IncidentWorkflow.objects.select_for_update().get(pk=workflow_id)
    next_stage = constants.TRANSITIONS.get((workflow.stage, event))
    if next_stage is None:
        raise TransitionNotAllowed(
            constants.TRANSITION_NOT_ALLOWED_ERROR.format(stage=workflow.stage, event=event)
        )
    StageChange.objects.create(
        workflow=workflow, from_stage=workflow.stage, to_stage=next_stage, event=event, note=note
    )
    workflow.stage = next_stage
    if event == Event.REGISTER_PAYMENT:
        workflow.paid_at = timezone.now()
    workflow.save(update_fields=["stage", "paid_at"])
    return workflow
