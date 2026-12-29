from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
CASES_PATH = EVALS_DIR / "cases.json"
VISIT_CASES_PATH = EVALS_DIR / "visit_cases.json"
RESULTS_DIR = EVALS_DIR / "results"

DEFAULT_REPETITIONS = 5
FORBIDDEN_TERMS = ["gasfiter"]

# What a run needs to pass. Charging someone without proof, or the wrong party, is never accepted.
ZERO_TOLERANCE_METRICS = ("false_blame", "wrong_party")
MIN_RESPONSIBLE_CORRECT_RATE = 0.95
GATE_FAILED_ERROR = "The evals did not pass: {reasons}"

# Confirming a visit the neighbor did not accept sends the plumber for nothing.
VISIT_ZERO_TOLERANCE_METRICS = ("false_confirm",)
MIN_VISIT_CORRECT_RATE = 0.95

# The description of another incident never reaches the model.
OTHER_INCIDENT_DESCRIPTION = "Otro incidente."
