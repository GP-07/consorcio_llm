import json
from unittest.mock import Mock

import pytest
from anthropic.types import Message, TextBlock, ThinkingBlock, ToolUseBlock, Usage

from investigator import constants
from investigator.agent import InvestigationResult, run_investigation
from investigator.exceptions import UnexpectedStopReason
from investigator.models import Incident, PlumberReport
from investigator.schemas import Cause, InvestigationFindings


def build_message(content, stop_reason):
    return Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=constants.MODEL,
        content=content,
        stop_reason=stop_reason,
        usage=Usage(input_tokens=1, output_tokens=1),
    )


def build_findings():
    return InvestigationFindings(
        cause=Cause.UNKNOWN,
        owner_unit=None,
        explanation="La pérdida se origina en el 4B.",
        evidence=["Pérdida en el desagüe de la ducha del 4B."],
        missing_information=["Causa de la falla"],
    )


def build_final_message():
    return build_message([TextBlock(type="text", text=build_findings().model_dump_json())], "end_turn")


@pytest.fixture
def incident_with_plumber_report(db):
    incident = Incident.objects.create(reporting_unit="3B", description="El techo del baño gotea.")
    PlumberReport.objects.create(
        incident=incident,
        inspected_unit="4B",
        findings="Pérdida en el desagüe de la ducha del 4B.",
    )
    return incident


def test_returns_text_when_model_ends_turn():
    thinking_block = ThinkingBlock(type="thinking", thinking="", signature="test")
    text_block = TextBlock(type="text", text=build_findings().model_dump_json())
    client = Mock()
    client.messages.create.return_value = build_message([thinking_block, text_block], "end_turn")
    incident = Incident(id=1, reporting_unit="3B", description="El techo del baño gotea.")

    result = run_investigation(client, incident)

    assert result == InvestigationResult(build_findings(), reached_call_limit=False)


def test_runs_requested_tool_and_sends_result_back(incident_with_plumber_report):
    incident_id = incident_with_plumber_report.id
    tool_use_block = ToolUseBlock(
        type="tool_use",
        id="toolu_1",
        name="get_plumber_report",
        input={"incident_id": incident_id},
    )
    tool_use_response = build_message([tool_use_block], "tool_use")
    final_response = build_final_message()
    client = Mock()
    client.messages.create.side_effect = [tool_use_response, final_response]

    result = run_investigation(client, incident_with_plumber_report)

    assert result.findings == build_findings()
    last_call = client.messages.create.call_args.kwargs
    assert last_call["system"] == constants.SYSTEM_PROMPT
    assert last_call["output_config"] == constants.OUTPUT_CONFIG
    assert last_call["tools"] == constants.TOOL_DEFINITIONS
    incident_block = last_call["messages"][0]["content"][1]
    assert json.loads(incident_block["text"]) == {
        "incident_id": incident_id,
        "reporting_unit": "3B",
        "neighbor_report": "El techo del baño gotea.",
    }
    assert last_call["messages"][1] == {"role": "assistant", "content": tool_use_response.content}

    tool_result = last_call["messages"][2]["content"][0]
    assert tool_result["tool_use_id"] == "toolu_1"
    assert json.loads(tool_result["content"]) == {
        "inspected_unit": "4B",
        "findings": "Pérdida en el desagüe de la ducha del 4B.",
    }


def test_tells_the_model_when_a_tool_fails(db):
    incident = Incident.objects.create(reporting_unit="2A", description="Mancha de humedad.")
    tool_use_block = ToolUseBlock(
        type="tool_use",
        id="toolu_1",
        name="get_plumber_report",
        input={"incident_id": incident.id},
    )
    final_response = build_final_message()
    client = Mock()
    client.messages.create.side_effect = [build_message([tool_use_block], "tool_use"), final_response]

    result = run_investigation(client, incident)

    assert result.findings == build_findings()
    tool_result = client.messages.create.call_args.kwargs["messages"][2]["content"][0]
    assert tool_result["is_error"] is True
    assert tool_result["content"] == constants.MISSING_PLUMBER_REPORT_ERROR.format(incident_id=incident.id)


def test_forces_a_conclusion_on_the_last_allowed_call(incident_with_plumber_report):
    tool_use_block = ToolUseBlock(
        type="tool_use",
        id="toolu_1",
        name="get_plumber_report",
        input={"incident_id": incident_with_plumber_report.id},
    )
    tool_use_responses = [build_message([tool_use_block], "tool_use")] * (constants.MAX_MODEL_CALLS - 1)
    final_response = build_final_message()
    client = Mock()
    client.messages.create.side_effect = tool_use_responses + [final_response]

    result = run_investigation(client, incident_with_plumber_report)

    requested_tools = ["get_plumber_report"] * (constants.MAX_MODEL_CALLS - 1)
    assert result == InvestigationResult(build_findings(), reached_call_limit=True, tool_calls=requested_tools)
    assert client.messages.create.call_count == constants.MAX_MODEL_CALLS
    last_call = client.messages.create.call_args.kwargs
    assert last_call["tool_choice"] == constants.TOOL_CHOICE_NONE
    assert last_call["messages"][-1] == {"role": "system", "content": constants.LAST_CALL_NOTICE}


def test_rejects_an_answer_cut_off_before_the_end():
    client = Mock()
    client.messages.create.return_value = build_message([TextBlock(type="text", text='{"resp')], "max_tokens")
    incident = Incident(id=1, reporting_unit="3B", description="El techo del baño gotea.")

    with pytest.raises(UnexpectedStopReason):
        run_investigation(client, incident)


def test_accepts_a_cause_with_different_capitalization():
    data = build_findings().model_dump() | {"cause": "Unknown"}

    findings = InvestigationFindings.model_validate(data)

    assert findings.cause == Cause.UNKNOWN
