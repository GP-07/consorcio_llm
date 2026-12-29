"""Running a set of evals is the same for every one: only the cases and the grading change."""

import json
import logging
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import anthropic
from django.core.management.base import BaseCommand, CommandError

from ai.models import LlmCall
from ai.shared import constants
from ai.shared.llm import collect_calls


@dataclass(frozen=True)
class EvalSuite:
    results_prefix: str
    cases_path: Path
    # (client, case, attempt) -> the row that is graded and saved.
    run_case: Callable
    describe_row: Callable
    summarize: Callable
    find_gate_failures: Callable


class EvalCommand(BaseCommand):
    """Run the cases against the real model and grade the answers."""

    suite: EvalSuite

    def add_arguments(self, parser):
        parser.add_argument("--repetitions", type=int, default=constants.DEFAULT_REPETITIONS)
        parser.add_argument("--case", help="Run only the case with this id.")

    def handle(self, *args, **options):
        # One log line per model call would bury the results.
        logging.getLogger("ai.shared.llm").setLevel(logging.WARNING)
        cases = load_cases(self.suite.cases_path, options["case"])
        client = anthropic.Anthropic()
        constants.RESULTS_DIR.mkdir(exist_ok=True)
        results_name = f"{self.suite.results_prefix}_{datetime.now():%Y-%m-%d_%H-%M-%S}.jsonl"
        results_path = constants.RESULTS_DIR / results_name

        rows = []
        calls = []
        with results_path.open("w") as results_file:
            for case in cases:
                for attempt in range(1, options["repetitions"] + 1):
                    row, case_calls = run_and_record(self.suite, client, case, attempt)
                    rows.append(row)
                    calls.extend(case_calls)
                    results_file.write(json.dumps(row, ensure_ascii=False) + "\n")
                    results_file.flush()
                    self.stdout.write(self.suite.describe_row(row))

        self.stdout.write("")
        self.stdout.write("\n".join(self.suite.summarize(rows)))
        self.stdout.write("")
        self.stdout.write("\n".join(describe_spend(calls)))
        self.stdout.write(f"\nresults: {results_path}")

        failures = self.suite.find_gate_failures(rows)
        if failures:
            # A non-zero exit code is what makes the CI job fail.
            raise CommandError(constants.GATE_FAILED_ERROR.format(reasons=", ".join(failures)))


def run_and_record(suite: EvalSuite, client, case: dict, attempt: int) -> tuple[dict, list[LlmCall]]:
    """Run one case and keep what its calls cost, although everything the case created is rolled back."""
    with collect_calls() as calls:
        try:
            row = suite.run_case(client, case, attempt)
        finally:
            # Also when the case blows up: those answers were paid for too.
            save_eval_calls(calls)
    return row | {"cost_usd": float(add_cost(calls)), "latency_ms": sum(call.latency_ms for call in calls)}, calls


def save_eval_calls(calls: list[LlmCall]) -> None:
    for call in calls:
        call.source = LlmCall.Source.EVAL
        # The incident the case created no longer exists.
        call.incident_id = None
    LlmCall.objects.bulk_create(calls)


def add_cost(calls: list[LlmCall]) -> Decimal:
    return sum((call.cost_usd for call in calls if call.cost_usd is not None), Decimal(0))


def describe_spend(calls: list[LlmCall]) -> list[str]:
    if not calls:
        return ["model calls: 0"]
    latencies = [call.latency_ms for call in calls]
    lines = [
        f"model calls: {len(calls)}",
        f"tokens: input {sum(call.input_tokens for call in calls)}, "
        f"output {sum(call.output_tokens for call in calls)}",
        f"cost: USD {add_cost(calls):.4f}",
        f"latency per call: median {statistics.median(latencies):.0f} ms, max {max(latencies)} ms",
    ]
    unpriced = sum(1 for call in calls if call.cost_usd is None)
    if unpriced:
        lines.append(f"calls without a price, not in the cost: {unpriced}")
    return lines


def load_cases(cases_path: Path, case_id: str | None = None) -> list[dict]:
    cases = json.loads(cases_path.read_text())
    if case_id is None:
        return cases
    selected = [case for case in cases if case["id"] == case_id]
    if not selected:
        raise CommandError(constants.UNKNOWN_CASE_ERROR.format(case_id=case_id))
    return selected
