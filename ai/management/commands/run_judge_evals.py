from ai.judge.evals.runner import SUITE
from ai.shared.eval_run import EvalCommand


class Command(EvalCommand):
    help = "Check the judge against notes with a known verdict."
    suite = SUITE
