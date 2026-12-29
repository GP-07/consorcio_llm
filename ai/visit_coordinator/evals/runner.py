"""How one visit case is run."""

import anthropic
from django.db import transaction

from ai.shared.eval_run import EvalSuite
from ai.visit_coordinator.agent import run_coordination
from ai.visit_coordinator.evals import constants
from ai.visit_coordinator.evals.grading import find_visit_gate_failures, grade_visit, summarize_visits
from visit_coordinator import constants as visit_constants
from visit_coordinator.models import NeighborMessage, Visit
from visit_coordinator.slots import parse_slot


def run_visit_case(client, case, attempt):
    row = {"case_id": case["id"], "attempt": attempt, "expected": case["expected_action"]}
    # Everything the case creates is rolled back, so the database stays as it was.
    with transaction.atomic():
        visit = Visit.objects.create(scheduled_slot=parse_slot(visit_constants.SAMPLE_SCHEDULED_SLOT))
        message = NeighborMessage.objects.create(visit=visit, text=case["neighbor_reply"])
        try:
            outcome = run_coordination(client, message, visit_constants.SAMPLE_AVAILABLE_SLOTS)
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


SUITE = EvalSuite(
    results_prefix="visits",
    cases_path=constants.CASES_PATH,
    run_case=run_visit_case,
    describe_row=describe_visit_row,
    summarize=summarize_visits,
    find_gate_failures=find_visit_gate_failures,
)
