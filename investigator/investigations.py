"""Investigating a report and keeping what came out of it."""

from django.utils import timezone

from investigator.agent import build_incident_data, parse_findings, request_investigation
from investigator.liability import count_completed_years, propose_liability, read_building_completion_date
from investigator.models import Incident, Investigation, PlumberReport


def find_latest_report(incident: Incident) -> PlumberReport | None:
    return incident.plumber_reports.order_by("-created_at").first()


def find_investigation(report: PlumberReport) -> Investigation | None:
    return report.investigations.order_by("-id").first()


def record_investigation(client, report: PlumberReport, involved_units=()) -> Investigation:
    # Read before calling the model: without it there is no proposal and the call would be wasted.
    completion_date = read_building_completion_date()
    incident_data = build_incident_data(report.incident, involved_units)
    response = request_investigation(client, incident_data)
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
