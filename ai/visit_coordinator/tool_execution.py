"""Entry point for what the model asks: it only knows the tool by its name."""

from ai.visit_coordinator import constants
from ai.visit_coordinator.message_turn import MessageTurn
from ai.visit_coordinator.tools import TOOLS_BY_NAME
from visit_coordinator.models import NeighborMessage, ToolCall, Visit
from visit_coordinator.slots import format_slot


def build_message_turn(visit: Visit, available_slots: list[str]) -> MessageTurn:
    return MessageTurn(
        scheduled_slot=format_slot(visit.scheduled_slot),
        available_slots=available_slots,
        proposed_slot=format_slot(visit.proposed_slot) if visit.proposed_slot else None,
    )


def execute_tool_call(
    message: NeighborMessage, turn: MessageTurn, name: str, arguments: dict
) -> ToolCall:
    tool_class = TOOLS_BY_NAME.get(name)
    if tool_class is None:
        error = constants.UNKNOWN_TOOL_ERROR.format(name=name)
        return ToolCall.objects.create(message=message, name=name, arguments=arguments, error=error)
    return tool_class.execute(message, turn, arguments)
