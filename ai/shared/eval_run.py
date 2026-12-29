"""Running a set of evals is the same for every one: only the cases and the grading change."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import anthropic
from django.core.management.base import BaseCommand, CommandError

from ai.shared import constants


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
        cases = load_cases(self.suite.cases_path, options["case"])
        client = anthropic.Anthropic()
        constants.RESULTS_DIR.mkdir(exist_ok=True)
        results_name = f"{self.suite.results_prefix}_{datetime.now():%Y-%m-%d_%H-%M-%S}.jsonl"
        results_path = constants.RESULTS_DIR / results_name

        rows = []
        with results_path.open("w") as results_file:
            for case in cases:
                for attempt in range(1, options["repetitions"] + 1):
                    row = self.suite.run_case(client, case, attempt)
                    rows.append(row)
                    results_file.write(json.dumps(row, ensure_ascii=False) + "\n")
                    results_file.flush()
                    self.stdout.write(self.suite.describe_row(row))

        self.stdout.write("")
        self.stdout.write("\n".join(self.suite.summarize(rows)))
        self.stdout.write(f"\nresults: {results_path}")

        failures = self.suite.find_gate_failures(rows)
        if failures:
            # A non-zero exit code is what makes the CI job fail.
            raise CommandError(constants.GATE_FAILED_ERROR.format(reasons=", ".join(failures)))


def load_cases(cases_path: Path, case_id: str | None = None) -> list[dict]:
    cases = json.loads(cases_path.read_text())
    if case_id is None:
        return cases
    selected = [case for case in cases if case["id"] == case_id]
    if not selected:
        raise CommandError(constants.UNKNOWN_CASE_ERROR.format(case_id=case_id))
    return selected
