class ToolError(Exception):
    """An expected tool failure, reported to the model so it can take it into account."""


class UnexpectedStopReason(Exception):
    """The model stopped before giving a complete answer."""


class MissingConfiguration(Exception):
    """A value the system needs was not provided by the environment."""
