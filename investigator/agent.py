import json
import logging
from datetime import timedelta

from django.utils import timezone

from investigator import constants
from investigator.exceptions import UnexpectedStopReason
from investigator.models import PlumberReport
from investigator.schemas import InvestigationFindings

logger = logging.getLogger(__name__)


def run_investigation(client, incident, involved_units=(), history=None):
    incident_data = build_incident_data(incident, involved_units, history)
    return parse_findings(request_investigation(client, incident_data))


def request_investigation(client, incident_data):
    response = client.messages.create(
        model=constants.MODEL,
        max_tokens=constants.MAX_TOKENS,
        system=constants.SYSTEM_PROMPT,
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
        {"type": "text", "text": constants.INVESTIGATION_PROMPT},
        {"type": "text", "text": json.dumps(incident_data, ensure_ascii=False)},
    ]


def build_incident_data(incident, involved_units=(), history=None):
    """What the model is told. `history` is where reports of other incidents are looked for."""
    history = PlumberReport.objects.all() if history is None else history
    since = timezone.now() - timedelta(days=constants.REPORT_WINDOW_DAYS)
    every_report = list(incident.plumber_reports.order_by("created_at", "id"))
    # The latest one is what is being investigated: it goes however old it is.
    own_reports = [report for report in every_report if report.created_at >= since or report == every_report[-1]]
    units = {incident.reporting_unit, *involved_units, *(report.inspected_unit for report in every_report)}
    other_reports = (
        history.filter(inspected_unit__in=units, created_at__gte=since)
        .exclude(incident=incident)
        .order_by("created_at", "id")
    )
    return {
        "reporting_unit": incident.reporting_unit,
        "neighbor_report": incident.description,
        "plumber_reports": [describe_report(report) for report in own_reports],
        "reports_of_other_incidents": [describe_report(report) for report in other_reports],
    }


def describe_report(report):
    return {
        "date": timezone.localdate(report.created_at).isoformat(),
        "inspected_unit": report.inspected_unit,
        "findings": report.findings,
    }
