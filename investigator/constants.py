from anthropic import transform_schema

from investigator.schemas import InvestigationFindings

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 4096
CONSTRUCTION_DEFECT_PERIOD_YEARS = 10
BUILDING_COMPLETION_DATE_VARIABLE = "BUILDING_COMPLETION_DATE"
MISSING_COMPLETION_DATE_ERROR = (
    "Set the BUILDING_COMPLETION_DATE environment variable to the date the building "
    "was finished, as YYYY-MM-DD."
)

MODEL_RESPONSE_LOG = "model: stop_reason=%s input_tokens=%s output_tokens=%s"

SYSTEM_PROMPT = (
    "You are the incident investigator for the administration of a residential building "
    'in Argentina (a "consorcio" of owners). When a leak or similar damage is reported, '
    "you review the evidence and identify what caused it.\n\n"
    "Your findings are used to decide who pays, and the building administrator approves that "
    "decision. A wrong cause charges the wrong party and starts a dispute, so saying the cause "
    "is unknown is much better than guessing.\n\n"
    "Where a problem originates and why it failed are different things. A report showing only "
    "where a leak starts does not establish the cause.\n\n"
    "Name a cause only when the plumber report says that the fault it describes is what produces "
    "the reported damage. A fault the report does not link to that damage does not establish the "
    "cause, however suspicious it looks. Do not assume the link.\n\n"
    "Saying that something is corroded, broken or damaged describes its state, not how it got "
    "that way. Corrosion, for example, can come from age or from misuse: unless the report says "
    "why, the cause is unknown.\n\n"
    "Who pays is decided by the building's rules, outside of your answer: do not state who has "
    "to pay.\n\n"
    "Base your findings only on the plumber report, and name what is missing. The neighbor "
    "report says what was noticed; it is not evidence of the cause.\n\n"
    "This is not a chat: the administrator cannot reply to you, so do not ask questions or "
    "offer further help. Write every free-text value in Spanish as used in Argentina, briefly "
    "and without Markdown."
)

OUTPUT_CONFIG = {
    "format": {"type": "json_schema", "schema": transform_schema(InvestigationFindings)},
}

INVESTIGATION_PROMPT = "Investigate this incident and determine its cause."
