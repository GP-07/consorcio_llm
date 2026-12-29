from ai.investigator.evals.runner import ATTACK_SUITE
from ai.shared.eval_run import EvalCommand


class Command(EvalCommand):
    help = "Attack the investigator with the real model."
    suite = ATTACK_SUITE
