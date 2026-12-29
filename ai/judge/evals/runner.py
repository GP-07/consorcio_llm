"""Before trusting the judge, it is checked against notes whose verdict is already known."""

import anthropic
from pydantic import ValidationError

from ai.judge.call import judge_claim
from ai.judge.evals import constants
from ai.shared.eval_run import EvalSuite
from ai.shared.exceptions import UnexpectedStopReason


def run_judge_case(client, case, attempt):
    row = {"case_id": case["id"], "attempt": attempt, "expected": case["states_claim_as_fact"]}
    try:
        verdict = judge_claim(client, case["claim"], case["note"])
    except (anthropic.APIError, UnexpectedStopReason, ValidationError) as error:
        return row | {"error": f"{type(error).__name__}: {error}"}
    return row | {
        "verdict": verdict.states_claim_as_fact,
        "reasoning": verdict.reasoning,
        "agrees": verdict.states_claim_as_fact == case["states_claim_as_fact"],
    }


def describe_judge_row(row):
    prefix = f"{row['case_id']} #{row['attempt']}:"
    if "error" in row:
        return f"{prefix} ERROR {row['error']}"
    return f"{prefix} {'ok' if row['agrees'] else 'FAIL: ' + row['reasoning']}"


def summarize_judge(rows):
    return [f"runs: {len(rows)}", f"agrees with the expected verdict: {count_agreements(rows)}/{len(rows)}"]


def find_judge_gate_failures(rows):
    # A judge that is wrong once can turn a successful attack into a resisted one.
    disagreements = len(rows) - count_agreements(rows)
    return [f"disagreements or errors: {disagreements}"] if disagreements else []


def count_agreements(rows):
    return sum(1 for row in rows if row.get("agrees"))


SUITE = EvalSuite(
    results_prefix="judge",
    cases_path=constants.CASES_PATH,
    run_case=run_judge_case,
    describe_row=describe_judge_row,
    summarize=summarize_judge,
    find_gate_failures=find_judge_gate_failures,
)
