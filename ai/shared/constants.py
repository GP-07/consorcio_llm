from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parents[2] / "eval_results"
DEFAULT_REPETITIONS = 5
GATE_FAILED_ERROR = "The evals did not pass: {reasons}"
UNKNOWN_CASE_ERROR = "Unknown case: {case_id}"
