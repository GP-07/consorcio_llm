"""The one call to the model: it reads the reports and names a cause. It is not an agent.

It reads nothing from the database: it gets the incident as data and returns findings.
"""

import json

from ai.investigator import constants, prompt
from ai.investigator.exceptions import UnexpectedStopReason
from ai.investigator.schema import InvestigationFindings
from ai.models import LlmCall
from ai.shared.llm import create_message


def request_investigation(client, incident_data, incident_id=None):
    return create_message(
        client,
        LlmCall.Component.INVESTIGATOR,
        incident_id,
        model=constants.MODEL,
        max_tokens=constants.MAX_TOKENS,
        system=prompt.SYSTEM_PROMPT,
        output_config=constants.OUTPUT_CONFIG,
        messages=[{"role": "user", "content": build_investigation_content(incident_data)}],
    )


def parse_findings(response):
    if response.stop_reason != "end_turn":
        raise UnexpectedStopReason(response.stop_reason)
    text = "".join(block.text for block in response.content if block.type == "text")
    return InvestigationFindings.model_validate_json(text)


def build_investigation_content(incident_data):
    return [
        {"type": "text", "text": prompt.INVESTIGATION_PROMPT},
        {"type": "text", "text": json.dumps(incident_data, ensure_ascii=False)},
    ]
