import json
import logging

from investigator import constants
from investigator.exceptions import UnexpectedStopReason
from investigator.models import PlumberReport
from investigator.schemas import InvestigationFindings

logger = logging.getLogger(__name__)


def run_investigation(client, incident):
    response = client.messages.create(
        model=constants.MODEL,
        max_tokens=constants.MAX_TOKENS,
        system=constants.SYSTEM_PROMPT,
        output_config=constants.OUTPUT_CONFIG,
        messages=[{"role": "user", "content": build_investigation_content(incident)}],
    )
    logger.info(
        constants.MODEL_RESPONSE_LOG,
        response.stop_reason,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return parse_findings(response)


def parse_findings(response):
    if response.stop_reason != "end_turn":
        raise UnexpectedStopReason(response.stop_reason)
    text = "".join(block.text for block in response.content if block.type == "text")
    return InvestigationFindings.model_validate_json(text)


def build_investigation_content(incident):
    incident_data = {
        "reporting_unit": incident.reporting_unit,
        "neighbor_report": incident.description,
        "plumber_report": read_plumber_report(incident),
    }
    return [
        {"type": "text", "text": constants.INVESTIGATION_PROMPT},
        {"type": "text", "text": json.dumps(incident_data, ensure_ascii=False)},
    ]


def read_plumber_report(incident):
    report = PlumberReport.objects.filter(incident=incident).order_by("-created_at").first()
    if report is None:
        return None
    return {"inspected_unit": report.inspected_unit, "findings": report.findings}
