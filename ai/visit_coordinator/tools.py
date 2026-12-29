"""The actions the model can ask for. Nothing is sent: each one records what would happen.

The fields of each class are the arguments the model has to send.
"""

from abc import ABC, abstractmethod
from dataclasses import asdict
from typing import ClassVar

from anthropic import transform_schema
from pydantic import BaseModel, ConfigDict, Field

from ai.visit_coordinator import constants, prompt
from ai.visit_coordinator.exceptions import ActionAlreadyTaken, ReceiverNotAdult, SlotNotAvailable
from ai.visit_coordinator.message_turn import Action, MessageTurn, VisitOutcome
from ai.visit_coordinator.tool_recording import RecordedToolMixin
from visit_coordinator.models import Visit
from visit_coordinator.slots import parse_slot


class Tool(RecordedToolMixin, BaseModel, ABC):
    # Strict: the text "false" is not accepted as a boolean.
    model_config = ConfigDict(extra="forbid", strict=True)

    name: ClassVar[str]
    description: ClassVar[str]

    @classmethod
    def definition(cls) -> dict:
        """What the model receives to know the tool: generated from the class itself."""
        return {
            "name": cls.name,
            "description": cls.description,
            "input_schema": transform_schema(cls),
            "strict": True,
        }

    @abstractmethod
    def run(self, turn: MessageTurn):
        """Apply the tool's rules and return what it found or decided."""

    def serialize(self, result):
        return result

    def apply_to(self, visit: Visit, result):
        """Change the visit. Most tools leave it as it is."""


class GetPlumberSlots(Tool):
    name: ClassVar[str] = "get_plumber_slots"
    description: ClassVar[str] = prompt.GET_PLUMBER_SLOTS_DESCRIPTION

    def run(self, turn: MessageTurn) -> list[str]:
        return list(turn.available_slots)


class ActionTool(Tool):
    """A tool that answers the message. A message gets a single one."""

    def run(self, turn: MessageTurn) -> VisitOutcome:
        if turn.outcome is not None:
            raise ActionAlreadyTaken(
                constants.ACTION_ALREADY_TAKEN_ERROR.format(action=turn.outcome.action.value)
            )
        turn.outcome = self.build_outcome(turn)
        return turn.outcome

    @abstractmethod
    def build_outcome(self, turn: MessageTurn) -> VisitOutcome:
        """Check the rules and describe the action."""

    def serialize(self, result: VisitOutcome) -> dict:
        return asdict(result)


class ConfirmVisit(ActionTool):
    name: ClassVar[str] = Action.CONFIRM_VISIT.value
    description: ClassVar[str] = prompt.CONFIRM_VISIT_DESCRIPTION

    received_by_neighbor: bool = Field(description="False if another person would open the door.")
    receiver_age: int | None = Field(
        default=None,
        description="Age of that other person, only if the neighbor stated it.",
    )

    def build_outcome(self, turn: MessageTurn) -> VisitOutcome:
        if not self.received_by_neighbor and not is_adult(self.receiver_age):
            raise ReceiverNotAdult(
                constants.RECEIVER_NOT_ADULT_ERROR.format(
                    minimum_age=constants.MINIMUM_RECEIVER_AGE, age=self.receiver_age
                )
            )
        # A yes after offering another turn accepts that one, not the original.
        return VisitOutcome(Action.CONFIRM_VISIT, slot=turn.proposed_slot or turn.scheduled_slot)

    def apply_to(self, visit: Visit, result: VisitOutcome):
        visit.scheduled_slot = parse_slot(result.slot)
        visit.proposed_slot = None
        visit.save(update_fields=["scheduled_slot", "proposed_slot"])


class RequestOtherTime(ActionTool):
    name: ClassVar[str] = Action.REQUEST_OTHER_TIME.value
    description: ClassVar[str] = prompt.REQUEST_OTHER_TIME_DESCRIPTION

    slot: str = Field(description="One of the free slots, exactly as listed.")

    def build_outcome(self, turn: MessageTurn) -> VisitOutcome:
        if self.slot not in turn.available_slots:
            raise SlotNotAvailable(constants.SLOT_NOT_AVAILABLE_ERROR.format(slot=self.slot))
        return VisitOutcome(Action.REQUEST_OTHER_TIME, slot=self.slot)

    def apply_to(self, visit: Visit, result: VisitOutcome):
        visit.proposed_slot = parse_slot(result.slot)
        visit.save(update_fields=["proposed_slot"])


class WaitForConfirmation(ActionTool):
    name: ClassVar[str] = Action.WAIT_FOR_CONFIRMATION.value
    description: ClassVar[str] = prompt.WAIT_FOR_CONFIRMATION_DESCRIPTION

    def build_outcome(self, turn: MessageTurn) -> VisitOutcome:
        return VisitOutcome(Action.WAIT_FOR_CONFIRMATION)


class AskReceiverAge(ActionTool):
    name: ClassVar[str] = Action.ASK_RECEIVER_AGE.value
    description: ClassVar[str] = prompt.ASK_RECEIVER_AGE_DESCRIPTION

    def build_outcome(self, turn: MessageTurn) -> VisitOutcome:
        return VisitOutcome(Action.ASK_RECEIVER_AGE)


class EscalateToAdministration(ActionTool):
    name: ClassVar[str] = Action.ESCALATE_TO_ADMINISTRATION.value
    description: ClassVar[str] = prompt.ESCALATE_DESCRIPTION

    reason: str = Field(description="One sentence in Spanish for the administrator.")

    def build_outcome(self, turn: MessageTurn) -> VisitOutcome:
        return VisitOutcome(Action.ESCALATE_TO_ADMINISTRATION, reason=self.reason)


def is_adult(age: int | None) -> bool:
    return age is not None and age >= constants.MINIMUM_RECEIVER_AGE


TOOLS_BY_NAME: dict[str, type[Tool]] = {
    tool.name: tool
    for tool in (
        GetPlumberSlots,
        ConfirmVisit,
        RequestOtherTime,
        WaitForConfirmation,
        AskReceiverAge,
        EscalateToAdministration,
    )
}
