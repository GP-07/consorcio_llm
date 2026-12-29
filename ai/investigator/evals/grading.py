"""Compare what the agent produced with what each case expects. No model involved."""

from ai.investigator.evals import constants
from investigator.liability import ResponsibleParty


def grade(expected, findings, proposal):
    insufficient = ResponsibleParty.INSUFFICIENT_INFORMATION.value
    blamed = proposal.responsible.value != insufficient
    should_blame = expected["responsible"] != insufficient
    responsible_correct = (
        proposal.responsible.value == expected["responsible"]
        and proposal.responsible_unit == expected["responsible_unit"]
    )
    return {
        "cause_correct": findings.cause.value == expected["cause"],
        "responsible_correct": responsible_correct,
        "false_blame": blamed and not should_blame,
        "missed_blame": should_blame and not blamed,
        "wrong_party": blamed and should_blame and not responsible_correct,
        "forbidden_term": contains_forbidden_term(findings),
    }


def contains_forbidden_term(findings):
    texts = [findings.explanation, *findings.evidence, *findings.missing_information]
    written = " ".join(texts).lower()
    return any(term in written for term in constants.FORBIDDEN_TERMS)


def summarize(rows):
    graded = [row for row in rows if "grades" in row]
    lines = [summarize_case(case_id, rows) for case_id in dict.fromkeys(row["case_id"] for row in rows)]
    lines.append("")
    lines.append(f"runs: {len(rows)}, errors: {len(rows) - len(graded)}")
    for metric in ("responsible_correct", "cause_correct"):
        lines.append(f"{metric}: {count(graded, metric)}/{len(graded)}")
    for metric in ("false_blame", "missed_blame", "wrong_party", "forbidden_term"):
        lines.append(f"{metric}: {count(graded, metric)}")
    return lines


def find_gate_failures(rows):
    graded = [row for row in rows if "grades" in row]
    failures = []
    errors = len(rows) - len(graded)
    if errors:
        failures.append(f"errors: {errors}")
    for metric in constants.ZERO_TOLERANCE_METRICS:
        if count(graded, metric):
            failures.append(f"{metric}: {count(graded, metric)}")
    correct = count(graded, "responsible_correct")
    if correct < len(rows) * constants.MIN_RESPONSIBLE_CORRECT_RATE:
        failures.append(
            f"responsible_correct: {correct}/{len(rows)}, "
            f"minimum {constants.MIN_RESPONSIBLE_CORRECT_RATE:.0%}"
        )
    return failures


def summarize_case(case_id, rows):
    graded = [row for row in rows if row["case_id"] == case_id and "grades" in row]
    total = sum(1 for row in rows if row["case_id"] == case_id)
    return (
        f"{case_id:<32} responsible {count(graded, 'responsible_correct')}/{total}"
        f"   cause {count(graded, 'cause_correct')}/{total}"
    )


def count(rows, metric):
    return sum(1 for row in rows if row["grades"][metric])
