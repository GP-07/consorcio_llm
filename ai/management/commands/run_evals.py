from ai.investigator.evals.runner import SUITE
from ai.shared.eval_run import EvalCommand


class Command(EvalCommand):
    help = "Run the investigator evals against the real model."
    suite = SUITE
