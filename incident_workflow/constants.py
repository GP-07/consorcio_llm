from incident_workflow.stages import Event, Stage

# Every move that exists. A pair that is not here is not allowed.
TRANSITIONS = {
    (Stage.REPORTED, Event.START_SCHEDULING): Stage.SCHEDULING_INSPECTION,
    (Stage.SCHEDULING_INSPECTION, Event.CONFIRM_VISIT): Stage.INSPECTION_CONFIRMED,
    (Stage.SCHEDULING_INSPECTION, Event.GIVE_UP): Stage.UNRESOLVED,
    (Stage.INSPECTION_CONFIRMED, Event.RECEIVE_REPORT): Stage.AWAITING_DECISION,
    (Stage.AWAITING_DECISION, Event.REQUEST_NEW_INSPECTION): Stage.SCHEDULING_INSPECTION,
    (Stage.AWAITING_DECISION, Event.APPROVE_RESPONSIBLE): Stage.AWAITING_PAYMENT,
    # The neighbor saying it was paid is not enough: the administration has to receive it.
    (Stage.AWAITING_PAYMENT, Event.REPORT_PAYMENT): Stage.VERIFYING_PAYMENT,
    (Stage.VERIFYING_PAYMENT, Event.REJECT_PAYMENT): Stage.AWAITING_PAYMENT,
    (Stage.VERIFYING_PAYMENT, Event.REGISTER_PAYMENT): Stage.SCHEDULING_REPAIR,
    (Stage.AWAITING_PAYMENT, Event.REGISTER_PAYMENT): Stage.SCHEDULING_REPAIR,
    (Stage.SCHEDULING_REPAIR, Event.CONFIRM_VISIT): Stage.REPAIR_CONFIRMED,
    (Stage.SCHEDULING_REPAIR, Event.GIVE_UP): Stage.UNRESOLVED,
    (Stage.REPAIR_CONFIRMED, Event.COMPLETE_REPAIR): Stage.AWAITING_ACCEPTANCE,
    (Stage.AWAITING_ACCEPTANCE, Event.ACCEPT_REPAIR): Stage.CLOSED,
    # A disagreement leaves the system: the owners settle it at the assembly.
    (Stage.AWAITING_PAYMENT, Event.DISAGREE): Stage.TO_ASSEMBLY,
    (Stage.SCHEDULING_REPAIR, Event.DISAGREE): Stage.TO_ASSEMBLY,
    (Stage.AWAITING_ACCEPTANCE, Event.DISAGREE): Stage.TO_ASSEMBLY,
}

PAYMENT_STAGES = (Stage.AWAITING_PAYMENT, Stage.VERIFYING_PAYMENT)

TRANSITION_NOT_ALLOWED_ERROR = "An incident in stage {stage} cannot take the event {event}."
EVENT_NEEDS_DATA_ERROR = "The event {event} needs data: use its own function."
RESPONSIBLE_NOT_DETERMINED_ERROR = (
    "Only a determined responsible party can be approved, with a unit if and only if it is an owner."
)
