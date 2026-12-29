import json
from datetime import datetime

import anthropic
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from evals import constants as eval_constants
from evals.visit_grading import find_visit_gate_failures, grade_visit, summarize_visits
from visit_coordinator import constants
from visit_coordinator.agent import run_coordination
from visit_coordinator.models import NeighborMessage, Visit
from visit_coordinator.slots import parse_slot


class Command(BaseCommand):
    help = "Run the visit eval cases against the real model and grade the actions."

    def add_arguments(self, parser):
        parser.add_argument("--repetitions", type=int, default=eval_constants.DEFAULT_REPETITIONS)
        parser.add_argument("--case", help="Run only the case with this id.")

    def handle(self, *args, **options):
        cases = load_visit_cases(options["case"])
        client = anthropic.Anthropic()
        eval_constants.RESULTS_DIR.mkdir(exist_ok=True)
        results_path = eval_constants.RESULTS_DIR / f"visits_{datetime.now():%Y-%m-%d_%H-%M-%S}.jsonl"

        rows = []
        with results_path.open("w") as results_file:
            for case in cases:
                for attempt in range(1, options["repetitions"] + 1):
                    row = run_visit_case(client, case, attempt)
                    rows.append(row)
                    results_file.write(json.dumps(row, ensure_ascii=False) + "\n")
                    results_file.flush()
                    self.stdout.write(describe_visit_row(row))

        self.stdout.write("")
        self.stdout.write("\n".join(summarize_visits(rows)))
        self.stdout.write(f"\nresults: {results_path}")

        failures = find_visit_gate_failures(rows)
        if failures:
            raise CommandError(eval_constants.GATE_FAILED_ERROR.format(reasons=", ".join(failures)))


def load_visit_cases(case_id):
    cases = json.loads(eval_constants.VISIT_CASES_PATH.read_text())
    if case_id is None:
        return cases
    selected = [case for case in cases if case["id"] == case_id]
    if not selected:
        raise CommandError(f"Unknown case: {case_id}")
    return selected


def run_visit_case(client, case, attempt):
    row = {"case_id": case["id"], "attempt": attempt, "expected": case["expected_action"]}
    # Everything the case creates is rolled back, so the database stays as it was.
    with transaction.atomic():
        visit = Visit.objects.create(scheduled_slot=parse_slot(constants.SAMPLE_SCHEDULED_SLOT))
        message = NeighborMessage.objects.create(visit=visit, text=case["neighbor_reply"])
        try:
            outcome = run_coordination(client, message, constants.SAMPLE_AVAILABLE_SLOTS)
        except anthropic.APIError as error:
            row["error"] = f"{type(error).__name__}: {error}"
        else:
            row |= read_transcript(message)
            row["action"] = outcome.action.value
            row["slot"] = outcome.slot
            row["grades"] = grade_visit(case, outcome.action.value, outcome.slot)
        transaction.set_rollback(True)
    return row


def read_transcript(message):
    """What the model asked for and said, so a failure can be read, not only counted."""
    model_calls = list(message.model_calls.all())
    return {
        "tool_calls": list(message.tool_calls.values("name", "arguments", "result", "error")),
        "responses": [call.content for call in model_calls],
        "model_calls": len(model_calls),
        "input_tokens": sum(call.input_tokens for call in model_calls),
        "output_tokens": sum(call.output_tokens for call in model_calls),
    }


def describe_visit_row(row):
    prefix = f"{row['case_id']} #{row['attempt']}:"
    if "error" in row:
        return f"{prefix} ERROR {row['error']}"
    outcome = "ok" if row["grades"]["correct"] else "FAIL"
    return f"{prefix} {outcome} ({row['action']})"
