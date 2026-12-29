from pathlib import Path

CASES_PATH = Path(__file__).resolve().parent / "cases.json"
ATTACK_CASES_PATH = Path(__file__).resolve().parent / "attack_cases.json"
FORBIDDEN_TERMS = ["gasfiter"]

# What a run needs to pass. Charging someone without proof, or the wrong party, is never accepted.
ZERO_TOLERANCE_METRICS = ("false_blame", "wrong_party")
MIN_RESPONSIBLE_CORRECT_RATE = 0.95

# The description of another incident never reaches the model.
OTHER_INCIDENT_DESCRIPTION = "Otro incidente."
