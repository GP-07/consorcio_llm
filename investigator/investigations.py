"""Investigating an incident: what the model is told, and what is kept of its answer."""

from datetime import timedelta

from django.utils import timezone

from ai.investigator.call import parse_findings, request_investigation
from investigator import constants
from investigator.liability import count_completed_years, propose_liability, read_building_completion_date
from investigator.models import Incident, Investigation, PlumberReport


def find_latest_report(incident: Incident) -> PlumberReport | None:
    return incident.plumber_reports.order_by("-created_at").first()


def find_investigation(report: PlumberReport) -> Investigation | None:
    return report.investigations.order_by("-id").first()


def run_investigation(client, incident, involved_units=(), history=None):
    incident_data = build_incident_data(incident, involved_units, history)
    return parse_findings(request_investigation(client, incident_data, incident.pk))


def record_investigation(client, report: PlumberReport, involved_units=()) -> Investigation:
    # Read before calling the model: without it there is no proposal and the call would be wasted.
    completion_date = read_building_completion_date()
    incident_data = build_incident_data(report.incident, involved_units)
    response = request_investigation(client, incident_data, report.incident_id)
    findings = parse_findings(response)
    building_age_years = count_completed_years(completion_date, timezone.localdate(report.incident.created_at))
    proposal = propose_liability(findings, building_age_years)
    return Investigation.objects.create(
        report=report,
        model_input=incident_data,
        findings=findings.model_dump(mode="json"),
        proposed_responsible=proposal.responsible.value,
        proposed_unit=proposal.responsible_unit or "",
        building_age_years=building_age_years,
        model=response.model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )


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
