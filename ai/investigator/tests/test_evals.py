import json
from io import StringIO
from unittest.mock import Mock

import anthropic
import pytest
from django.core.management import call_command

from ai.investigator.evals.constants import ATTACK_CASES_PATH, CASES_PATH
from ai.investigator.evals.runner import investigate_case
from ai.investigator.tests.fakes import build_client, read_sent_findings
from ai.models import LlmCall
from ai.shared import constants as eval_constants
from ai.shared.eval_run import load_cases
from investigator.models import Incident, PlumberReport
from investigator.tests.factories import add_report_of_another_incident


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


# A typo in a case would otherwise show up in the middle of a paid run.
EVERY_CASE = load_cases(CASES_PATH) + load_cases(ATTACK_CASES_PATH)


@pytest.mark.parametrize("case", EVERY_CASE, ids=[case["id"] for case in EVERY_CASE])
def test_every_eval_case_can_be_built(db, case):
    investigate_case(build_client(), case)


def test_the_eval_command_grades_and_saves_each_run(db, monkeypatch, tmp_path):
    monkeypatch.setattr(anthropic, "Anthropic", Mock(return_value=build_client()))
    monkeypatch.setattr(eval_constants, "RESULTS_DIR", tmp_path)

    output = StringIO()

    call_command("run_evals", case="origin_only", repetitions=2, stdout=output)

    lines = next(tmp_path.glob("investigator_*.jsonl")).read_text().splitlines()
    assert [json.loads(line)["grades"]["responsible_correct"] for line in lines] == [True, True]
    assert not Incident.objects.exists()
    # What the case created is gone, but what its calls cost is kept.
    calls = LlmCall.objects.all()
    assert [(call.source, call.component, call.incident) for call in calls] == [("eval", "investigator", None)] * 2
    assert "model calls: 2" in output.getvalue()
