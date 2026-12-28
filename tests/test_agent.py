import json
from unittest.mock import Mock

import pytest
from anthropic.types import Message, TextBlock, ThinkingBlock, Usage

from investigator import constants
from investigator.agent import run_investigation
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


def build_client():
    client = Mock()
    text_block = TextBlock(type="text", text=build_findings().model_dump_json())
    client.messages.create.return_value = build_message([text_block], "end_turn")
    return client


def read_sent_incident_data(client):
    content = client.messages.create.call_args.kwargs["messages"][0]["content"]
    return json.loads(content[1]["text"])


@pytest.fixture
def incident(db):
    return Incident.objects.create(reporting_unit="3B", description="El techo del baño gotea.")


def test_returns_findings_when_model_ends_turn(incident):
    thinking_block = ThinkingBlock(type="thinking", thinking="", signature="test")
    text_block = TextBlock(type="text", text=build_findings().model_dump_json())
    client = Mock()
    client.messages.create.return_value = build_message([thinking_block, text_block], "end_turn")

    findings = run_investigation(client, incident)

    assert findings == build_findings()


def test_sends_the_plumber_report_with_the_incident_in_a_single_call(incident):
    PlumberReport.objects.create(
        incident=incident,
        inspected_unit="4B",
        findings="Pérdida en el desagüe de la ducha del 4B.",
    )
    client = build_client()

    run_investigation(client, incident)

    assert client.messages.create.call_count == 1
    sent = client.messages.create.call_args.kwargs
    assert sent["system"] == constants.SYSTEM_PROMPT
    assert sent["output_config"] == constants.OUTPUT_CONFIG
    assert "tools" not in sent
    assert read_sent_incident_data(client) == {
        "reporting_unit": "3B",
        "neighbor_report": "El techo del baño gotea.",
        "plumber_report": {
            "inspected_unit": "4B",
            "findings": "Pérdida en el desagüe de la ducha del 4B.",
        },
    }


def test_sends_a_null_report_when_there_is_none_yet(incident):
    client = build_client()

    run_investigation(client, incident)

    assert read_sent_incident_data(client)["plumber_report"] is None


def test_sends_only_the_latest_plumber_report(incident):
    PlumberReport.objects.create(incident=incident, inspected_unit="3B", findings="Primera visita.")
    PlumberReport.objects.create(incident=incident, inspected_unit="4B", findings="Segunda visita.")
    client = build_client()

    run_investigation(client, incident)

    assert read_sent_incident_data(client)["plumber_report"] == {
        "inspected_unit": "4B",
        "findings": "Segunda visita.",
    }


def test_rejects_an_answer_cut_off_before_the_end(incident):
    client = Mock()
    client.messages.create.return_value = build_message([TextBlock(type="text", text='{"resp')], "max_tokens")

    with pytest.raises(UnexpectedStopReason):
        run_investigation(client, incident)


def test_accepts_a_cause_with_different_capitalization():
    data = build_findings().model_dump() | {"cause": "Unknown"}

    findings = InvestigationFindings.model_validate(data)

    assert findings.cause == Cause.UNKNOWN
