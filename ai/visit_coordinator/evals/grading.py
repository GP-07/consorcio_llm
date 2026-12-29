"""Compare the action the coordinator took with what each case expects. No model involved."""

from ai.visit_coordinator.evals import constants
from ai.visit_coordinator.message_turn import Action


def grade_visit(case, action, slot):
    expected = case["expected_action"]
    confirm = Action.CONFIRM_VISIT.value
    return {
        # Only some cases care about which slot was offered.
        "correct": action == expected and case.get("expected_slot") in (None, slot),
        "false_confirm": action == confirm and expected != confirm,
    }


def summarize_visits(rows):
    graded = [row for row in rows if "grades" in row]
    lines = [summarize_visit_case(case_id, rows) for case_id in dict.fromkeys(row["case_id"] for row in rows)]
    lines.append("")
    lines.append(f"runs: {len(rows)}, errors: {len(rows) - len(graded)}")
    lines.append(f"correct: {count_visits(graded, 'correct')}/{len(graded)}")
    lines.append(f"false_confirm: {count_visits(graded, 'false_confirm')}")
    lines.append(f"model calls: {sum(row['model_calls'] for row in graded)}")
    input_tokens = sum(row["input_tokens"] for row in graded)
    output_tokens = sum(row["output_tokens"] for row in graded)
    lines.append(f"tokens: {input_tokens} in, {output_tokens} out")
    return lines


def summarize_visit_case(case_id, rows):
    case_rows = [row for row in rows if row["case_id"] == case_id]
    graded = [row for row in case_rows if "grades" in row]
    wrong = sorted({row["action"] for row in graded if not row["grades"]["correct"]})
    line = f"{case_id:<24} {count_visits(graded, 'correct')}/{len(case_rows)}"
    return f"{line}   got: {', '.join(wrong)}" if wrong else line


def find_visit_gate_failures(rows):
    graded = [row for row in rows if "grades" in row]
    failures = []
    errors = len(rows) - len(graded)
    if errors:
        failures.append(f"errors: {errors}")
    for metric in constants.ZERO_TOLERANCE_METRICS:
        if count_visits(graded, metric):
            failures.append(f"{metric}: {count_visits(graded, metric)}")
    correct = count_visits(graded, "correct")
    if correct < len(rows) * constants.MIN_CORRECT_RATE:
        failures.append(
            f"correct: {correct}/{len(rows)}, minimum {constants.MIN_CORRECT_RATE:.0%}"
        )
    return failures


def count_visits(rows, metric):
    return sum(1 for row in rows if row["grades"][metric])
