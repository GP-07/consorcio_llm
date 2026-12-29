"""A fake model for the investigator, and how to read what it was told."""

import json
from unittest.mock import Mock

from anthropic.types import Message, TextBlock, Usage

from ai.investigator import constants
from ai.investigator.schema import Cause, InvestigationFindings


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


def read_sent_findings(client, key):
    return [report["findings"] for report in read_sent_incident_data(client)[key]]
