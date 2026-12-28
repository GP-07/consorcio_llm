from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
CASES_PATH = EVALS_DIR / "cases.json"
RESULTS_DIR = EVALS_DIR / "results"

DEFAULT_REPETITIONS = 5
FORBIDDEN_TERMS = ["gasfiter"]
