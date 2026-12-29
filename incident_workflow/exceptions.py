class WorkflowError(Exception):
    """The incident cannot do what was asked."""


class TransitionNotAllowed(WorkflowError):
    pass


class ResponsibleNotDetermined(WorkflowError):
    pass
