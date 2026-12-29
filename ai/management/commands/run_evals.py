import logging

from ai.investigator.evals.runner import SUITE
from ai.shared.eval_run import EvalCommand


class Command(EvalCommand):
    help = "Run the investigator evals against the real model."
    suite = SUITE

    def handle(self, *args, **options):
        # One log line per model call would bury the results.
        logging.getLogger("ai.investigator").setLevel(logging.WARNING)
        super().handle(*args, **options)
