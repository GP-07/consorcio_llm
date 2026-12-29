"""The loop: the model picks tools, the code runs them, until the message has an action."""

import json

from ai.models import LlmCall
from ai.shared.llm import create_message
from ai.visit_coordinator import constants, prompt
from ai.visit_coordinator.message_turn import MessageTurn, VisitOutcome
from ai.visit_coordinator.tool_execution import build_message_turn, execute_tool_call
from ai.visit_coordinator.tools import TOOLS_BY_NAME, EscalateToAdministration, GetPlumberSlots
from visit_coordinator.models import ModelCall, NeighborMessage


def run_coordination(client, message: NeighborMessage, available_slots: list[str]) -> VisitOutcome:
    turn = build_message_turn(message.visit, available_slots)
    conversation = [{"role": "user", "content": build_message_content(message, turn)}]

    for _ in range(constants.MAX_MODEL_CALLS):
        response = call_model(client, message, conversation)
        if response.stop_reason != "tool_use":
            break
        results = run_requested_tools(message, turn, response)
        # The action ends the turn: another call would only cost money.
        if turn.outcome is not None:
            return turn.outcome
        conversation.append({"role": "assistant", "content": response.content})
        conversation.append({"role": "user", "content": results})

    return escalate_unanswered_message(message, turn, response.stop_reason)


def call_model(client, message: NeighborMessage, conversation: list):
    response = create_message(
        client,
        LlmCall.Component.VISIT_COORDINATOR,
        message.visit.incident_id,
        model=constants.MODEL,
        max_tokens=constants.MAX_TOKENS,
        system=prompt.SYSTEM_PROMPT,
        tools=[tool.definition() for tool in TOOLS_BY_NAME.values()],
        messages=conversation,
    )
    ModelCall.objects.create(
        message=message,
        stop_reason=response.stop_reason,
        content=[block.model_dump(mode="json") for block in response.content],
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
    return response


def run_requested_tools(message: NeighborMessage, turn: MessageTurn, response) -> list[dict]:
    return [run_requested_tool(message, turn, block) for block in response.content if block.type == "tool_use"]


def run_requested_tool(message: NeighborMessage, turn: MessageTurn, block) -> dict:
    tool_call = execute_tool_call(message, turn, block.name, block.input)
    return {
        "type": "tool_result",
        "tool_use_id": block.id,
        "content": tool_call.error or json.dumps(tool_call.result, ensure_ascii=False),
        "is_error": bool(tool_call.error),
    }


def escalate_unanswered_message(message: NeighborMessage, turn: MessageTurn, stop_reason: str) -> VisitOutcome:
    # No message is left without an answer: a person takes it.
    reason = constants.UNANSWERED_MESSAGE_REASON.format(stop_reason=stop_reason)
    execute_tool_call(message, turn, EscalateToAdministration.name, {"reason": reason})
    return turn.outcome


def build_message_content(message: NeighborMessage, turn: MessageTurn) -> str:
    visit_data = {
        "scheduled_slot": turn.scheduled_slot,
        "proposed_slot": turn.proposed_slot,
        "earlier_messages": read_earlier_messages(message),
        "neighbor_message": message.text,
    }
    return json.dumps(visit_data, ensure_ascii=False)


def read_earlier_messages(message: NeighborMessage) -> list[dict]:
    earlier = message.visit.messages.filter(id__lt=message.id).prefetch_related("tool_calls")
    return [{"neighbor_message": previous.text, "action": read_action(previous)} for previous in earlier]


def read_action(message: NeighborMessage) -> dict | None:
    actions = [
        call.result
        for call in message.tool_calls.all()
        if call.name != GetPlumberSlots.name and not call.error
    ]
    return actions[0] if actions else None
