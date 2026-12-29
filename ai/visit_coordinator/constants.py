MINIMUM_RECEIVER_AGE = 18

RECEIVER_NOT_ADULT_ERROR = (
    "The visit cannot be confirmed: whoever receives the plumber must be at least "
    "{minimum_age} years old, and the age given was {age}."
)
SLOT_NOT_AVAILABLE_ERROR = "The plumber is not free at {slot}."
ACTION_ALREADY_TAKEN_ERROR = "An action was already taken for this message: {action}."
UNKNOWN_TOOL_ERROR = "There is no tool called {name}."
INVALID_ARGUMENTS_ERROR = "Invalid arguments for {name}: {reason}."

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 4096
MAX_MODEL_CALLS = 4
UNANSWERED_MESSAGE_REASON = "The model took no action (last stop_reason: {stop_reason})."
