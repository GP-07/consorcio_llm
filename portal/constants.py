"""Texts and settings of the screens. Everything a neighbor reads is in Spanish."""

from ai.investigator.schema import Cause
from ai.visit_coordinator.message_turn import Action
from incident_workflow.stages import Event, Stage
from investigator.liability import ResponsibleParty

SCHEDULING_STAGES = (Stage.SCHEDULING_INSPECTION, Stage.SCHEDULING_REPAIR)

# Every message costs a model call, so its length is limited.
MAX_MESSAGE_LENGTH = 500

TIMELINE_STEPS = (
    ("Reclamo recibido", (Stage.REPORTED,)),
    ("Visita de inspección", (Stage.SCHEDULING_INSPECTION,)),
    ("Informe del plomero", (Stage.INSPECTION_CONFIRMED,)),
    ("Decisión de la administración", (Stage.AWAITING_DECISION,)),
    ("Pago", (Stage.AWAITING_PAYMENT, Stage.VERIFYING_PAYMENT)),
    ("Reparación", (Stage.SCHEDULING_REPAIR, Stage.REPAIR_CONFIRMED)),
    ("Conformidad", (Stage.AWAITING_ACCEPTANCE,)),
    ("Cerrado", (Stage.CLOSED,)),
)
STAGES_OUT_OF_THE_PATH = {
    Stage.UNRESOLVED: "Cerrado sin resolver",
    Stage.TO_ASSEMBLY: "A tratar en asamblea",
}

WAITING_REVIEW = "La administración está revisando tu reclamo"
WAITING_YOUR_REPLY = "Esperamos tu respuesta"
WAITING_OTHER_REPLY = "Esperando la respuesta de otro vecino"
WAITING_SCHEDULING = "La administración está coordinando la visita"
WAITING_ADMINISTRATION_ANSWER = "La administración está revisando tu mensaje"
WAITING_YOUR_PAYMENT = "Te toca pagar la reparación"
WAITING_PAYMENT_NOT_RECEIVED = "La administración no registró tu pago"
WAITING_YOUR_ACCEPTANCE = "Falta tu conformidad"
WAITING_BY_STAGE = {
    Stage.REPORTED: WAITING_REVIEW,
    Stage.INSPECTION_CONFIRMED: "Esperando la visita del plomero",
    Stage.AWAITING_DECISION: "La administración está analizando el informe",
    Stage.AWAITING_PAYMENT: "Esperando el pago",
    Stage.VERIFYING_PAYMENT: "La administración está verificando el pago",
    Stage.REPAIR_CONFIRMED: "Esperando la reparación",
    Stage.AWAITING_ACCEPTANCE: "Esperando la conformidad",
    Stage.CLOSED: "Cerrado",
    **STAGES_OUT_OF_THE_PATH,
}

RESPONSIBLE_NOT_INFORMED = "Todavía no se informa"
RESPONSIBLE_IS_YOU = "Vos"
RESPONSIBLE_OWNER = "El propietario del {unit}"
RESPONSIBLE_NAMES = {
    ResponsibleParty.BUILDING: "El consorcio",
    ResponsibleParty.BUILDER: "La constructora",
}

SAMPLE_REPAIR_SLOT = "2027-01-21T10:00"

SLOT_DISPLAY_FORMAT = r"l j \d\e F \a \l\a\s H:i"
ASK_SCHEDULED_SLOT = "El plomero puede pasar el {slot}. ¿Lo podés recibir?"
ASK_PROPOSED_SLOT = "¿Podés recibir al plomero el {slot}?"
# Fixed replies: the model decides the action, it does not write to the neighbor.
REPLIES = {
    Action.CONFIRM_VISIT: "Listo, confirmamos la visita para el {slot}.",
    Action.REQUEST_OTHER_TIME: "¿Podés el {slot}?",
    Action.WAIT_FOR_CONFIRMATION: "Quedamos esperando tu confirmación.",
    Action.ASK_RECEIVER_AGE: "¿Qué edad tiene quien va a recibir al plomero?",
    Action.ESCALATE_TO_ADMINISTRATION: "Le pasamos tu mensaje a la administración.",
}
REPLY_MISSING = "No pudimos procesar este mensaje."
MESSAGE_FAILED = "No pudimos procesar tu mensaje. Probá de nuevo en un rato."

DEMO_REPORTING_UNIT = "3B"
DEMO_INVOLVED_UNIT = "4B"
DEMO_LEAK = "El techo del baño gotea."
DEMO_DAMP = "Humedad en la pared de la cocina."
DEMO_DOWNPIPE = "Se filtra agua de la bajada común."
DEMO_TERRACE = "La canilla de la terraza pierde."
DEMO_BEDROOM = "Mancha de humedad en el dormitorio."
DEMO_CEILING = "Se descascara el techo del living."
DEMO_FINDINGS = "La pérdida viene del desagüe de la ducha del 4B, que gotea sobre el techo del 3B."

# What follows is only for the administration.
MAX_FINDINGS_LENGTH = 2000

STAGE_NAMES = {
    Stage.REPORTED: "Reclamo recibido",
    Stage.SCHEDULING_INSPECTION: "Coordinando la inspección",
    Stage.INSPECTION_CONFIRMED: "Inspección confirmada",
    Stage.AWAITING_DECISION: "Esperando la decisión",
    Stage.AWAITING_PAYMENT: "Esperando el pago",
    Stage.VERIFYING_PAYMENT: "Pago a verificar",
    Stage.SCHEDULING_REPAIR: "Coordinando la reparación",
    Stage.REPAIR_CONFIRMED: "Reparación confirmada",
    Stage.AWAITING_ACCEPTANCE: "Esperando la conformidad",
    **STAGES_OUT_OF_THE_PATH,
    Stage.CLOSED: "Cerrado",
}

# What the administration may do in each stage. A stage that is not here has nothing to do.
ADMINISTRATION_ACTIONS = {
    Stage.REPORTED: ("schedule_visit",),
    Stage.SCHEDULING_INSPECTION: ("schedule_visit", "confirm_visit", "give_up"),
    Stage.INSPECTION_CONFIRMED: ("load_report",),
    Stage.AWAITING_DECISION: ("investigate", "decide"),
    Stage.AWAITING_PAYMENT: ("register_payment",),
    Stage.VERIFYING_PAYMENT: ("register_payment", "reject_payment"),
    Stage.SCHEDULING_REPAIR: ("schedule_visit", "confirm_visit", "give_up"),
    Stage.REPAIR_CONFIRMED: ("complete_repair",),
}
# Which event opens the scheduling of a visit, when it is not already open.
EVENTS_BEFORE_A_VISIT = {
    Stage.REPORTED: Event.START_SCHEDULING,
    Stage.AWAITING_DECISION: Event.REQUEST_NEW_INSPECTION,
}
# The actions that need no data: each one is just an event.
EVENTS_BY_ACTION = {
    "confirm_visit": Event.CONFIRM_VISIT,
    "give_up": Event.GIVE_UP,
    "register_payment": Event.REGISTER_PAYMENT,
    "reject_payment": Event.REJECT_PAYMENT,
    "complete_repair": Event.COMPLETE_REPAIR,
}
# Button text, and what is asked before doing it.
ACTION_BUTTONS = {
    "confirm_visit": ("Confirmar la visita", "¿Confirmás la visita con el turno actual?"),
    "give_up": ("Cerrar sin resolver", "El incidente se cierra sin resolver y no se puede deshacer. ¿Seguimos?"),
    "register_payment": ("Registrar el pago recibido", "¿Confirmás que la administración recibió el pago?"),
    "reject_payment": ("No recibimos el pago", "El incidente vuelve a esperar el pago. ¿Seguimos?"),
    "complete_repair": ("La reparación está hecha", "¿Confirmás que la reparación está hecha?"),
}

PENDING_SCHEDULE = "Coordinar la visita"
PENDING_MESSAGE = "Responder un mensaje derivado"
PENDING_PAYMENT = "Pagar y registrar el pago"
PENDING_BY_STAGE = {
    Stage.REPORTED: PENDING_SCHEDULE,
    Stage.INSPECTION_CONFIRMED: "Cargar el informe del plomero",
    Stage.AWAITING_DECISION: "Decidir quién paga",
    Stage.VERIFYING_PAYMENT: "Confirmar el pago",
    Stage.REPAIR_CONFIRMED: "Marcar la reparación como hecha",
}

MAX_INSTRUCTIONS_LENGTH = 1000
# The one answer to a report that does not say who pays.
NEW_INSPECTION = "new_inspection"
# The values, not the enum members: a template would render those as ResponsibleParty.BUILDING.
DECISION_CHOICES = (
    # Nothing comes chosen: who pays is never decided by leaving a default.
    ("", "Elegí qué hacer"),
    (ResponsibleParty.UNIT_OWNER.value, "Paga el propietario de una unidad"),
    (ResponsibleParty.BUILDING.value, "Paga el consorcio"),
    (ResponsibleParty.BUILDER.value, "Paga la constructora"),
    (NEW_INSPECTION, "No alcanza para decidir: nueva inspección"),
)
VISIT_UNIT_MISSING = "Indicá a quién se le pregunta."
VISIT_SLOT_MISSING = "Indicá el turno."
RESPONSIBLE_UNIT_MISSING = "Indicá qué unidad paga."

PROPOSAL_INSUFFICIENT = "No alcanza la información para proponer"
CAUSE_NAMES = {
    Cause.OWNER_MODIFICATION_OR_MISUSE: "Modificación o mal uso de un propietario",
    Cause.ORIGINAL_INSTALLATION_WEAR: "Desgaste de la instalación original",
    Cause.CONSTRUCTION_DEFECT: "Defecto de construcción",
    Cause.UNKNOWN: "No se pudo establecer",
}
INVESTIGATION_FAILED = "El investigador no pudo responder. Probá de nuevo en un rato."
INVESTIGATION_UNCONFIGURED = "Falta configurar BUILDING_COMPLETION_DATE: sin la antigüedad del edificio no hay propuesta."
