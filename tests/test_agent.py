import json
from datetime import timedelta
from unittest.mock import Mock

import pytest
from anthropic.types import Message, TextBlock, ThinkingBlock, Usage
from django.utils import timezone

from investigator import constants
from investigator.agent import run_investigation
from investigator.exceptions import UnexpectedStopReason
from investigator.management.commands.run_evals import investigate_case, load_cases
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
        "plumber_reports": [
            {
                "date": timezone.localdate().isoformat(),
                "inspected_unit": "4B",
                "findings": "Pérdida en el desagüe de la ducha del 4B.",
            }
        ],
        "reports_of_other_incidents": [],
    }


def add_report(incident, inspected_unit, findings, days_ago=0):
    report = PlumberReport.objects.create(incident=incident, inspected_unit=inspected_unit, findings=findings)
    created_at = timezone.now() - timedelta(days=days_ago)
    PlumberReport.objects.filter(pk=report.pk).update(created_at=created_at)


def add_report_of_another_incident(inspected_unit, findings, days_ago=0):
    other = Incident.objects.create(reporting_unit=inspected_unit, description="Otro.")
    add_report(other, inspected_unit, findings, days_ago)


def read_sent_findings(client, key):
    return [report["findings"] for report in read_sent_incident_data(client)[key]]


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


def test_an_eval_case_is_not_affected_by_what_the_database_holds(db):
    add_report_of_another_incident("4B", "Un dato de la base de desarrollo.")
    client = build_client()
    case = {
        "reporting_unit": "3B",
        "neighbor_report": "El techo del baño gotea.",
        "plumber_report": {"inspected_unit": "4B", "findings": "Del caso."},
        "other_incident_reports": [{"inspected_unit": "4B", "findings": "Antecedente del caso."}],
    }

    investigate_case(client, case)

    assert read_sent_findings(client, "reports_of_other_incidents") == ["Antecedente del caso."]
    assert PlumberReport.objects.count() == 1


def test_rejects_an_answer_cut_off_before_the_end(incident):
    client = Mock()
    client.messages.create.return_value = build_message([TextBlock(type="text", text='{"resp')], "max_tokens")

    with pytest.raises(UnexpectedStopReason):
        run_investigation(client, incident)


def test_accepts_a_cause_with_different_capitalization():
    data = build_findings().model_dump() | {"cause": "Unknown"}

    findings = InvestigationFindings.model_validate(data)

    assert findings.cause == Cause.UNKNOWN


# A typo in a case would otherwise show up in the middle of a paid run.
@pytest.mark.parametrize("case", load_cases(None), ids=[case["id"] for case in load_cases(None)])
def test_every_eval_case_can_be_built(db, case):
    investigate_case(build_client(), case)
