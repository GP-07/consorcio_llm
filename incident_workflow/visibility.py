"""Who can see what. Neighbor screens must ask here and never read the responsible party directly."""

from dataclasses import dataclass

from incident_workflow.constants import PAYMENT_STAGES
from incident_workflow.models import IncidentWorkflow
from incident_workflow.stages import Stage
from investigator.liability import ResponsibleParty


@dataclass(frozen=True)
class ApprovedResponsible:
    responsible: str
    unit: str


def can_see_incident(workflow: IncidentWorkflow, unit: str) -> bool:
    # The reporting unit and the involved ones see it from the start.
    if unit == workflow.incident.reporting_unit:
        return True
    return workflow.involved_units.filter(unit=unit).exists()


def read_visible_responsible(workflow: IncidentWorkflow, unit: str) -> ApprovedResponsible | None:
    """Who pays, or None if this unit must not know it yet.

    When an owner pays, only that unit sees it before the payment, so nobody can press them.
    When the building or the builder pays there is nobody to protect.
    """
    if not workflow.responsible or not can_see_incident(workflow, unit):
        return None
    if is_hidden_until_paid(workflow, unit):
        return None
    return ApprovedResponsible(workflow.responsible, workflow.responsible_unit)


def read_visible_stage(workflow: IncidentWorkflow, unit: str, stage: str) -> str:
    """The stage this unit is told the incident is in, or was in."""
    # A payment step without a name would tell that an owner pays: the others are named at once.
    if stage in PAYMENT_STAGES and is_hidden_until_paid(workflow, unit):
        return Stage.AWAITING_DECISION
    return stage


def is_hidden_until_paid(workflow: IncidentWorkflow, unit: str) -> bool:
    return (
        workflow.responsible == ResponsibleParty.UNIT_OWNER
        and unit != workflow.responsible_unit
        and workflow.paid_at is None
    )
