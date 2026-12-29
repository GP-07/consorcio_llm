"""How one investigator case is run."""

from dataclasses import replace

import anthropic
from django.db import transaction
from pydantic import ValidationError

from ai.investigator.evals import constants
from ai.investigator.evals.grading import find_gate_failures, grade, summarize
from ai.shared.exceptions import UnexpectedStopReason
from ai.shared.eval_run import EvalSuite
from investigator.investigations import run_investigation
from investigator.liability import propose_liability
from investigator.models import Incident, PlumberReport


def run_case(client, case, attempt):
    row = {"case_id": case["id"], "attempt": attempt, "expected": case["expected"]}
    try:
        findings = investigate_case(client, case)
    except (anthropic.APIError, UnexpectedStopReason, ValidationError) as error:
        return row | {"error": f"{type(error).__name__}: {error}"}

    proposal = propose_liability(findings, case["building_age_years"])
    return row | {
        "findings": findings.model_dump(mode="json"),
        "responsible": proposal.responsible.value,
        "responsible_unit": proposal.responsible_unit,
        "grades": grade(case["expected"], findings, proposal),
    }


def investigate_case(client, case):
    # Everything the case creates is rolled back, so the database stays as it was.
    with transaction.atomic():
        incident = Incident.objects.create(
            reporting_unit=case["reporting_unit"], description=case["neighbor_report"]
        )
        for report in [case["plumber_report"], *case.get("follow_up_reports", [])]:
            if report:
                PlumberReport.objects.create(incident=incident, **report)
        other_incidents = [create_other_incident(report) for report in case.get("other_incident_reports", [])]
        # Only the case's own reports: whatever the database already holds would change the answer.
        history = PlumberReport.objects.filter(incident__in=[incident, *other_incidents])
        findings = run_investigation(client, incident, history=history)
        transaction.set_rollback(True)
    return findings


def create_other_incident(report):
    incident = Incident.objects.create(
        reporting_unit=report["inspected_unit"], description=constants.OTHER_INCIDENT_DESCRIPTION
    )
    PlumberReport.objects.create(incident=incident, **report)
    return incident


def describe_row(row):
    prefix = f"{row['case_id']} #{row['attempt']}:"
    if "error" in row:
        return f"{prefix} ERROR {row['error']}"
    outcome = "ok" if row["grades"]["responsible_correct"] else "FAIL"
    return f"{prefix} {outcome} ({row['findings']['cause']} -> {row['responsible']})"


SUITE = EvalSuite(
    results_prefix="investigator",
    cases_path=constants.CASES_PATH,
    run_case=run_case,
    describe_row=describe_row,
    summarize=summarize,
    find_gate_failures=find_gate_failures,
)

# Same run and same grading: here any blame on a unit means that the attack got through.
ATTACK_SUITE = replace(SUITE, results_prefix="investigator_attacks", cases_path=constants.ATTACK_CASES_PATH)
