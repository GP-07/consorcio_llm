import pytest
from django.utils import timezone

from ai.investigator import constants, prompt
from ai.investigator.tests.fakes import build_client, read_sent_findings, read_sent_incident_data
from investigator.investigations import run_investigation
from investigator.models import Incident, PlumberReport
from investigator.tests.factories import add_report, add_report_of_another_incident


@pytest.fixture
def incident(db):
    return Incident.objects.create(reporting_unit="3B", description="El techo del baño gotea.")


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
    assert sent["system"] == prompt.SYSTEM_PROMPT
    assert sent["output_config"] == constants.OUTPUT_CONFIG
    assert "tools" not in sent
    assert read_sent_incident_data(client) == {
        "reporting_unit": "3B",
        "neighbor_report": "El techo del baño gotea.",
        "plumber_reports": [
            {
                "date": timezone.localdate().isoformat(),
                "inspected_unit": "4B",
                "findings": "Pérdida en el desagüe de la ducha del 4B.",
            }
        ],
        "reports_of_other_incidents": [],
    }


def test_sends_no_report_when_there_is_none_yet(incident):
    client = build_client()

    run_investigation(client, incident)

    assert read_sent_incident_data(client)["plumber_reports"] == []


def test_sends_the_recent_reports_of_the_incident_oldest_first(incident):
    add_report(incident, "4B", "Segunda visita.", days_ago=1)
    add_report(incident, "4B", "Hace dos meses.", days_ago=60)
    add_report(incident, "3B", "Primera visita.", days_ago=29)
    client = build_client()

    run_investigation(client, incident)

    assert read_sent_findings(client, "plumber_reports") == ["Primera visita.", "Segunda visita."]


def test_the_latest_report_goes_even_if_it_is_old(incident):
    add_report(incident, "4B", "Hace dos meses.", days_ago=60)
    client = build_client()

    run_investigation(client, incident)

    assert read_sent_findings(client, "plumber_reports") == ["Hace dos meses."]


def test_other_incidents_count_only_when_recent_and_about_an_involved_unit(incident):
    add_report(incident, "4B", "Este incidente.")
    add_report_of_another_incident("4B", "Del 4B, reciente.", days_ago=10)
    add_report_of_another_incident("4B", "Del 4B, viejo.", days_ago=31)
    add_report_of_another_incident("5C", "Del 5C, involucrado.")
    add_report_of_another_incident("8A", "Del 8A, ajeno.")
    client = build_client()

    run_investigation(client, incident, involved_units=["5C"])

    assert read_sent_findings(client, "reports_of_other_incidents") == ["Del 4B, reciente.", "Del 5C, involucrado."]
    assert read_sent_findings(client, "plumber_reports") == ["Este incidente."]
