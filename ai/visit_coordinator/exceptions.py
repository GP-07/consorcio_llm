class ToolError(Exception):
    """A tool refused to act. The message is meant to be sent back to the model."""


class ReceiverNotAdult(ToolError):
    pass


class SlotNotAvailable(ToolError):
    pass


class ActionAlreadyTaken(ToolError):
    pass
