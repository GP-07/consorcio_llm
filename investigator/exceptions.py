class UnexpectedStopReason(Exception):
    """The model stopped before giving a complete answer."""


class MissingConfiguration(Exception):
    """A value the system needs was not provided by the environment."""
