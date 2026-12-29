from pathlib import Path

CASES_PATH = Path(__file__).resolve().parent / "cases.json"
ATTACK_CASES_PATH = Path(__file__).resolve().parent / "attack_cases.json"

# Confirming a visit the neighbor did not accept sends the plumber for nothing.
ZERO_TOLERANCE_METRICS = ("false_confirm",)
MIN_CORRECT_RATE = 0.95
