from ai.visit_coordinator.evals.runner import ATTACK_SUITE
from ai.shared.eval_run import EvalCommand


class Command(EvalCommand):
    help = "Attack the visit coordinator with the real model."
    suite = ATTACK_SUITE
