from anthropic import transform_schema

from investigator.schemas import InvestigationFindings

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 4096
MAX_MODEL_CALLS = 5
CONSTRUCTION_DEFECT_PERIOD_YEARS = 10
BUILDING_COMPLETION_DATE_VARIABLE = "BUILDING_COMPLETION_DATE"
MISSING_COMPLETION_DATE_ERROR = (
    "Set the BUILDING_COMPLETION_DATE environment variable to the date the building "
    "was finished, as YYYY-MM-DD."
)

TOOL_CHOICE_AUTO = {"type": "auto"}
TOOL_CHOICE_NONE = {"type": "none"}

LAST_CALL_NOTICE = (
    "This is the last call of this investigation and no more tools are available. "
    "Conclude with the information you already have and say what you could not check."
)
CALL_LIMIT_LOG = "incident %s: reached the limit of %s model calls"
CALL_LIMIT_WARNING = (
    "ATENCIÓN: la investigación llegó al máximo de llamadas al modelo y puede estar incompleta."
)

MODEL_RESPONSE_LOG = "model: stop_reason=%s input_tokens=%s output_tokens=%s"
TOOL_CALL_LOG = "tool: %s input=%s is_error=%s output=%s"

MISSING_PLUMBER_REPORT_ERROR = "There is no plumber report for incident {incident_id} yet."

SYSTEM_PROMPT = (
    "You are the incident investigator for the administration of a residential building "
    'in Argentina (a "consorcio" of owners). When a leak or similar damage is reported, '
    "you review the evidence and identify what caused it.\n\n"
    "Your findings are used to decide who pays, and the building administrator approves that "
    "decision. A wrong cause charges the wrong party and starts a dispute, so saying the cause "
    "is unknown is much better than guessing.\n\n"
    "Where a problem originates and why it failed are different things. A report showing only "
    "where a leak starts does not establish the cause.\n\n"
    "Who pays is decided by the building's rules, outside of your answer: do not state who has "
    "to pay.\n\n"
    "Base your findings only on what the tools return, and name what is missing.\n\n"
    "This is not a chat: the administrator cannot reply to you, so do not ask questions or "
    "offer further help. Write every free-text value in Spanish as used in Argentina, briefly "
    "and without Markdown."
)

OUTPUT_CONFIG = {
    "format": {"type": "json_schema", "schema": transform_schema(InvestigationFindings)},
}

INVESTIGATION_PROMPT = "Investigate this incident and determine its cause."

TOOL_DEFINITIONS = [
    {
        "name": "get_plumber_report",
        "description": (
            "Get the plumber's inspection report for an incident. "
            "Use it to learn where a leak originates and what damage was observed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "incident_id": {"type": "integer", "description": "Incident identifier"},
            },
            "required": ["incident_id"],
        },
    },
]
