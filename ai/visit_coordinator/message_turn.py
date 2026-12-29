"""One message from the neighbor: what was known when it arrived, and the action taken.

It lives only while that message is handled. What lasts between messages is the state of the
visit, which is not modelled yet.
"""

from dataclasses import dataclass
from enum import Enum


class Action(str, Enum):
    CONFIRM_VISIT = "confirm_visit"
    REQUEST_OTHER_TIME = "request_other_time"
    WAIT_FOR_CONFIRMATION = "wait_for_confirmation"
    ASK_RECEIVER_AGE = "ask_receiver_age"
    ESCALATE_TO_ADMINISTRATION = "escalate_to_administration"


@dataclass(frozen=True)
class VisitOutcome:
    action: Action
    slot: str | None = None
    reason: str | None = None


@dataclass
class MessageTurn:
    scheduled_slot: str
    available_slots: list[str]
    # Offered in an earlier message and not answered yet.
    proposed_slot: str | None = None
    outcome: VisitOutcome | None = None
