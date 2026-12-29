"""The one call to the model: it reads the reports and names a cause. It is not an agent.

It knows nothing about the database: it gets the incident as data and returns findings.
"""

import json
import logging

from ai.investigator import constants, prompt
from ai.investigator.exceptions import UnexpectedStopReason
from ai.investigator.schema import InvestigationFindings

logger = logging.getLogger(__name__)


def request_investigation(client, incident_data):
    response = client.messages.create(
        model=constants.MODEL,
        max_tokens=constants.MAX_TOKENS,
        system=prompt.SYSTEM_PROMPT,
        output_config=constants.OUTPUT_CONFIG,
        messages=[{"role": "user", "content": build_investigation_content(incident_data)}],
    )
    logger.info(
        constants.MODEL_RESPONSE_LOG,
        response.stop_reason,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return response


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
