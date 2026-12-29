from django.db import transaction
from pydantic import ValidationError

from ai.visit_coordinator import constants
from ai.visit_coordinator.exceptions import ToolError
from ai.visit_coordinator.message_turn import MessageTurn
from visit_coordinator.models import NeighborMessage, ToolCall


class RecordedToolMixin:
    """Runs a tool with the arguments the model sent and leaves a ToolCall, acted or refused."""

    @classmethod
    def execute(cls, message: NeighborMessage, turn: MessageTurn, arguments: dict) -> ToolCall:
        tool_call = ToolCall(message=message, name=cls.name, arguments=arguments)
        with transaction.atomic():
            try:
                tool = cls.model_validate(arguments)
                result = tool.run(turn)
            except ValidationError as error:
                tool_call.error = constants.INVALID_ARGUMENTS_ERROR.format(name=cls.name, reason=error)
            except ToolError as error:
                tool_call.error = str(error)
            else:
                tool_call.result = tool.serialize(result)
                tool.apply_to(message.visit, result)
            tool_call.save()
        return tool_call
