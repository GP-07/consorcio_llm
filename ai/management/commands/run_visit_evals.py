from ai.shared.eval_run import EvalCommand
from ai.visit_coordinator.evals.runner import SUITE


class Command(EvalCommand):
    help = "Run the visit coordinator evals against the real model."
    suite = SUITE
