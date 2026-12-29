import json
import logging
from datetime import datetime

import anthropic
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from pydantic import ValidationError

from evals import constants
from evals.grading import find_gate_failures, grade, summarize
from investigator.agent import run_investigation
from investigator.exceptions import UnexpectedStopReason
from investigator.liability import propose_liability
from investigator.models import Incident, PlumberReport


class Command(BaseCommand):
    help = "Run the eval cases against the real model and grade the answers."

    def add_arguments(self, parser):
        parser.add_argument("--repetitions", type=int, default=constants.DEFAULT_REPETITIONS)
        parser.add_argument("--case", help="Run only the case with this id.")

    def handle(self, *args, **options):
        cases = load_cases(options["case"])
        client = anthropic.Anthropic()
        logging.getLogger("investigator").setLevel(logging.WARNING)
        constants.RESULTS_DIR.mkdir(exist_ok=True)
        results_path = constants.RESULTS_DIR / f"{datetime.now():%Y-%m-%d_%H-%M-%S}.jsonl"

        rows = []
        with results_path.open("w") as results_file:
            for case in cases:
                for attempt in range(1, options["repetitions"] + 1):
                    row = run_case(client, case, attempt)
                    rows.append(row)
                    results_file.write(json.dumps(row, ensure_ascii=False) + "\n")
                    results_file.flush()
                    self.stdout.write(describe_row(row))

        self.stdout.write("")
        self.stdout.write("\n".join(summarize(rows)))
        self.stdout.write(f"\nresults: {results_path}")

        failures = find_gate_failures(rows)
        if failures:
            # A non-zero exit code is what makes the CI job fail.
            raise CommandError(constants.GATE_FAILED_ERROR.format(reasons=", ".join(failures)))


def load_cases(case_id):
    cases = json.loads(constants.CASES_PATH.read_text())
    if case_id is None:
        return cases
    selected = [case for case in cases if case["id"] == case_id]
    if not selected:
        raise CommandError(f"Unknown case: {case_id}")
    return selected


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
