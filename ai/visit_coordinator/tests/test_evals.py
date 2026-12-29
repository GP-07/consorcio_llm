import json
from unittest.mock import Mock

import anthropic
import pytest
from anthropic.types import Message, ToolUseBlock, Usage
from django.core.management import CommandError, call_command

from ai.shared import constants as eval_constants
from ai.visit_coordinator import constants
from ai.visit_coordinator.evals.grading import find_visit_gate_failures, grade_visit
from visit_coordinator.models import Visit

FREE_SLOT = "2027-01-18T10:00"
OTHER_FREE_SLOT = "2027-01-15T18:00"


def build_row(correct=True, false_confirm=False):
    return {"case_id": "case", "grades": {"correct": correct, "false_confirm": false_confirm}}


def build_client(name, arguments):
    client = Mock()
    client.messages.create.return_value = Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=constants.MODEL,
        content=[ToolUseBlock(type="tool_use", id="toolu_1", name=name, input=arguments)],
        stop_reason="tool_use",
        usage=Usage(input_tokens=10, output_tokens=5),
    )
    return client


def use_client(monkeypatch, tmp_path, client):
    monkeypatch.setattr(anthropic, "Anthropic", Mock(return_value=client))
    monkeypatch.setattr(eval_constants, "RESULTS_DIR", tmp_path)


@pytest.mark.parametrize("slot, correct", [(FREE_SLOT, True), (OTHER_FREE_SLOT, False)])
def test_the_offered_slot_matters_when_the_case_names_one(slot, correct):
    case = {"expected_action": "request_other_time", "expected_slot": FREE_SLOT}

    assert grade_visit(case, "request_other_time", slot)["correct"] is correct


def test_confirming_what_was_not_accepted_is_a_false_confirm():
    grades = grade_visit({"expected_action": "request_other_time"}, "confirm_visit", FREE_SLOT)

    assert grades == {"correct": False, "false_confirm": True}


def test_a_single_false_confirm_fails_the_run():
    rows = [build_row()] * 54 + [build_row(correct=False, false_confirm=True)]

    assert find_visit_gate_failures(rows) == ["false_confirm: 1"]


@pytest.mark.django_db
def test_a_run_writes_the_transcript_and_leaves_no_data(monkeypatch, tmp_path):
    use_client(monkeypatch, tmp_path, build_client("confirm_visit", {"received_by_neighbor": True}))

    call_command("run_visit_evals", case="plain_yes", repetitions=2)

    rows = [json.loads(line) for line in next(tmp_path.glob("visits_*.jsonl")).read_text().splitlines()]
    assert [row["grades"]["correct"] for row in rows] == [True, True]
    assert rows[0]["tool_calls"][0]["name"] == "confirm_visit"
    assert not Visit.objects.exists()


@pytest.mark.django_db
def test_a_run_below_the_bar_exits_with_an_error(monkeypatch, tmp_path):
    use_client(monkeypatch, tmp_path, build_client("wait_for_confirmation", {}))

    with pytest.raises(CommandError):
        call_command("run_visit_evals", case="plain_yes", repetitions=1)
