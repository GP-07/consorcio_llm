"""What one unit sees of an incident and what it can do. Templates only print what comes from here."""

from operator import attrgetter

from django.utils import timezone
from django.utils.formats import date_format

from ai.visit_coordinator.agent import read_action
from ai.visit_coordinator.message_turn import Action
from incident_workflow.models import IncidentWorkflow
from incident_workflow.stages import Event, Stage
from incident_workflow.visibility import read_visible_responsible, read_visible_stage
from portal import constants
from visit_coordinator.models import NeighborMessage, Visit
from visit_coordinator.slots import parse_slot


def find_current_visit(workflow: IncidentWorkflow) -> Visit | None:
    # Picked in Python so that a screen that prefetched the visits does not query again.
    return max(workflow.incident.visits.all(), key=attrgetter("id"), default=None)


def awaits_reply(workflow: IncidentWorkflow, unit: str, visit: Visit | None) -> bool:
    return workflow.stage in constants.SCHEDULING_STAGES and visit is not None and visit.unit == unit


def can_accept_repair(workflow: IncidentWorkflow, unit: str) -> bool:
    return workflow.stage == Stage.AWAITING_ACCEPTANCE and unit == workflow.incident.reporting_unit


def can_pay(workflow: IncidentWorkflow, unit: str) -> bool:
    return workflow.stage == Stage.AWAITING_PAYMENT and unit == workflow.responsible_unit


def can_disagree(workflow: IncidentWorkflow, unit: str, visit: Visit | None) -> bool:
    if workflow.stage == Stage.AWAITING_PAYMENT:
        return can_pay(workflow, unit)
    if workflow.stage == Stage.SCHEDULING_REPAIR:
        return awaits_reply(workflow, unit, visit)
    return can_accept_repair(workflow, unit)


def describe_waiting(workflow: IncidentWorkflow, unit: str, visit: Visit | None) -> tuple[str, bool]:
    """What the incident is waiting for, and whether it is this unit's turn."""
    if workflow.stage in constants.SCHEDULING_STAGES:
        if visit is None:
            return constants.WAITING_SCHEDULING, False
        if not awaits_reply(workflow, unit, visit):
            return constants.WAITING_OTHER_REPLY, False
        if was_escalated(visit):
            return constants.WAITING_ADMINISTRATION_ANSWER, False
        return constants.WAITING_YOUR_REPLY, True
    if can_pay(workflow, unit):
        if was_payment_rejected(workflow):
            return constants.WAITING_PAYMENT_NOT_RECEIVED, True
        return constants.WAITING_YOUR_PAYMENT, True
    if can_accept_repair(workflow, unit):
        return constants.WAITING_YOUR_ACCEPTANCE, True
    return constants.WAITING_BY_STAGE[read_visible_stage(workflow, unit, workflow.stage)], False


def was_payment_rejected(workflow: IncidentWorkflow) -> bool:
    last_change = workflow.changes.last()
    return last_change is not None and last_change.event == Event.REJECT_PAYMENT


def was_escalated(visit: Visit) -> bool:
    messages = list(visit.messages.all())
    return bool(messages) and is_escalation(messages[-1])


def is_escalation(message: NeighborMessage) -> bool:
    action = read_action(message)
    return action is not None and action["action"] == Action.ESCALATE_TO_ADMINISTRATION


def describe_responsible(workflow: IncidentWorkflow, unit: str) -> str:
    approved = read_visible_responsible(workflow, unit)
    if approved is None:
        return constants.RESPONSIBLE_NOT_INFORMED
    if approved.unit == unit:
        return constants.RESPONSIBLE_IS_YOU
    if approved.unit:
        return constants.RESPONSIBLE_OWNER.format(unit=approved.unit)
    return constants.RESPONSIBLE_NAMES[approved.responsible]


def build_timeline(workflow: IncidentWorkflow, unit: str) -> list[dict]:
    changes = list(workflow.changes.all())
    entered_at = {Stage.REPORTED: workflow.created_at}
    for change in changes:
        entered_at.setdefault(change.to_stage, change.created_at)
    out_of_the_path = workflow.stage in constants.STAGES_OUT_OF_THE_PATH
    # An incident that left the path keeps the steps it had gone through.
    reached = changes[-1].from_stage if out_of_the_path else workflow.stage
    reached = read_visible_stage(workflow, unit, reached)
    current = next(index for index, (_, stages) in enumerate(constants.TIMELINE_STEPS) if reached in stages)
    steps = constants.TIMELINE_STEPS[: current + 1] if out_of_the_path else constants.TIMELINE_STEPS
    timeline = [
        {
            "label": label,
            # A step still pending has no date: it could tell what is being hidden.
            "date": next((entered_at[stage] for stage in stages if stage in entered_at), None)
            if index <= current
            else None,
            "state": read_step_state(index, current, out_of_the_path),
        }
        for index, (label, stages) in enumerate(steps)
    ]
    if out_of_the_path:
        label = constants.STAGES_OUT_OF_THE_PATH[workflow.stage]
        timeline.append({"label": label, "date": entered_at[workflow.stage], "state": "current"})
    return timeline


def read_step_state(index: int, current: int, out_of_the_path: bool) -> str:
    if index < current or (index == current and out_of_the_path):
        return "done"
    return "current" if index == current else "pending"


def format_slot_for_screen(slot) -> str:
    return date_format(timezone.localtime(slot), constants.SLOT_DISPLAY_FORMAT)


def build_question(visit: Visit) -> str:
    if visit.proposed_slot:
        return constants.ASK_PROPOSED_SLOT.format(slot=format_slot_for_screen(visit.proposed_slot))
    return constants.ASK_SCHEDULED_SLOT.format(slot=format_slot_for_screen(visit.scheduled_slot))


def build_conversation(visit: Visit) -> list[dict]:
    messages = visit.messages.prefetch_related("tool_calls")
    return [{"text": message.text, "reply": build_reply(read_action(message))} for message in messages]


def build_reply(action: dict | None) -> str:
    if action is None:
        return constants.REPLY_MISSING
    slot = format_slot_for_screen(parse_slot(action["slot"])) if action["slot"] else ""
    return constants.REPLIES[action["action"]].format(slot=slot)


def build_incident_context(workflow: IncidentWorkflow, unit: str) -> dict:
    visit = find_current_visit(workflow)
    waiting, your_turn = describe_waiting(workflow, unit, visit)
    # What a neighbor wrote is only for that neighbor.
    own_visit = visit is not None and visit.unit == unit
    reply_open = awaits_reply(workflow, unit, visit)
    return {
        "unit": unit,
        "workflow": workflow,
        "incident": workflow.incident,
        "waiting": waiting,
        "your_turn": your_turn,
        "responsible": describe_responsible(workflow, unit),
        "timeline": build_timeline(workflow, unit),
        "conversation": build_conversation(visit) if own_visit else [],
        "question": build_question(visit) if reply_open else "",
        "can_pay": can_pay(workflow, unit),
        "can_accept": can_accept_repair(workflow, unit),
        "can_disagree": can_disagree(workflow, unit, visit),
    }
