"""What the administration sees of an incident and what it can do. It sees everything."""

from ai.visit_coordinator.agent import read_action
from incident_workflow.models import IncidentWorkflow
from incident_workflow.stages import Stage
from investigator.investigations import find_investigation, find_latest_report
from investigator.liability import ResponsibleParty
from investigator.models import Investigation
from portal import constants, neighbor_view
from visit_coordinator.models import Visit


def read_allowed_actions(workflow: IncidentWorkflow, visit: Visit | None) -> tuple[str, ...]:
    actions = constants.ADMINISTRATION_ACTIONS.get(workflow.stage, ())
    if "investigate" in actions and not can_investigate(workflow):
        actions = tuple(action for action in actions if action != "investigate")
    if visit is None:
        # There is nothing to confirm yet.
        actions = tuple(action for action in actions if action != "confirm_visit")
    return actions


def can_investigate(workflow: IncidentWorkflow) -> bool:
    # Asking twice about the same report costs money and invites picking the answer one likes.
    report = find_latest_report(workflow.incident)
    return report is not None and find_investigation(report) is None


def find_current_investigation(workflow: IncidentWorkflow) -> Investigation | None:
    # A proposal about an older report no longer says anything.
    report = find_latest_report(workflow.incident)
    return find_investigation(report) if report else None


def read_pending_action(workflow: IncidentWorkflow, visit: Visit | None) -> str:
    """What the incident is waiting for from the administration, or nothing."""
    if workflow.stage in constants.SCHEDULING_STAGES:
        if visit is None:
            return constants.PENDING_SCHEDULE
        # Any derived message of this visit, even if the neighbor wrote again afterwards.
        if any(neighbor_view.is_escalation(message) for message in visit.messages.all()):
            return constants.PENDING_MESSAGE
        return ""
    if workflow.stage == Stage.AWAITING_PAYMENT:
        # An owner pays on their own: only then is there nothing to do but wait.
        return "" if workflow.responsible == ResponsibleParty.UNIT_OWNER else constants.PENDING_PAYMENT
    return constants.PENDING_BY_STAGE.get(workflow.stage, "")


def build_summary(workflow: IncidentWorkflow) -> dict:
    visit = neighbor_view.find_current_visit(workflow)
    return {
        "incident": workflow.incident,
        "stage": constants.STAGE_NAMES[workflow.stage],
        "pending": read_pending_action(workflow, visit),
        "units": [workflow.incident.reporting_unit, *(involved.unit for involved in workflow.involved_units.all())],
    }


def build_detail(workflow: IncidentWorkflow) -> dict:
    visit = neighbor_view.find_current_visit(workflow)
    allowed = read_allowed_actions(workflow, visit)
    return {
        **build_summary(workflow),
        "responsible": describe_responsible(workflow),
        "paid_at": workflow.paid_at,
        "reports": workflow.incident.plumber_reports.order_by("id"),
        "visits": [build_visit(each) for each in workflow.incident.visits.order_by("id")],
        "history": [build_change(change) for change in workflow.changes.all()],
        "proposal": build_proposal(find_current_investigation(workflow)),
        "allowed": allowed,
        "instructions": visit.plumber_instructions if visit else "",
        "buttons": [
            {"action": action, "label": label, "question": question}
            for action, (label, question) in constants.ACTION_BUTTONS.items()
            if action in allowed
        ],
    }


def describe_responsible(workflow: IncidentWorkflow) -> str:
    if not workflow.responsible:
        return ""
    if workflow.responsible_unit:
        return constants.RESPONSIBLE_OWNER.format(unit=workflow.responsible_unit)
    return constants.RESPONSIBLE_NAMES[workflow.responsible]


def build_proposal(investigation: Investigation | None) -> dict | None:
    if investigation is None:
        return None
    findings = investigation.findings
    return {
        "responsible": describe_proposed_responsible(investigation),
        "cause": constants.CAUSE_NAMES[findings["cause"]],
        "explanation": findings["explanation"],
        "evidence": findings["evidence"],
        "missing_information": findings["missing_information"],
        "building_age_years": investigation.building_age_years,
        "reports_read": len(investigation.model_input.get("plumber_reports", [])),
        "other_reports": investigation.model_input.get("reports_of_other_incidents", []),
    }


def describe_proposed_responsible(investigation: Investigation) -> str:
    if investigation.proposed_responsible == ResponsibleParty.INSUFFICIENT_INFORMATION:
        return constants.PROPOSAL_INSUFFICIENT
    if investigation.proposed_unit:
        return constants.RESPONSIBLE_OWNER.format(unit=investigation.proposed_unit)
    return constants.RESPONSIBLE_NAMES[investigation.proposed_responsible]


def read_decision_defaults(workflow: IncidentWorkflow) -> dict:
    """The decision form starts with what the report and the proposal suggest."""
    report = find_latest_report(workflow.incident)
    defaults = {"unit": report.inspected_unit if report else workflow.incident.reporting_unit}
    investigation = find_current_investigation(workflow)
    if investigation is None:
        return defaults
    defaults["instructions"] = "\n".join(investigation.findings["missing_information"])
    # Preselecting another inspection commits no money, unlike preselecting who pays.
    if investigation.proposed_responsible == ResponsibleParty.INSUFFICIENT_INFORMATION:
        return defaults | {"choice": constants.NEW_INSPECTION}
    return defaults | {
        "choice": investigation.proposed_responsible,
        "responsible_unit": investigation.proposed_unit,
    }


def build_visit(visit: Visit) -> dict:
    return {
        "unit": visit.unit,
        "instructions": visit.plumber_instructions,
        "slot": neighbor_view.format_slot_for_screen(visit.scheduled_slot),
        "messages": [build_message(message) for message in visit.messages.all()],
    }


def build_message(message) -> dict:
    action = read_action(message)
    escalated = neighbor_view.is_escalation(message)
    return {
        "text": message.text,
        "reply": neighbor_view.build_reply(action),
        "reason": action["reason"] if escalated else "",
    }


def build_change(change) -> dict:
    return {
        "date": change.created_at,
        "stage": constants.STAGE_NAMES[change.to_stage],
        "note": change.note,
    }
