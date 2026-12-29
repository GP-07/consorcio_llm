from decimal import Decimal
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parents[2] / "eval_results"
DEFAULT_REPETITIONS = 5
GATE_FAILED_ERROR = "The evals did not pass: {reasons}"
UNKNOWN_CASE_ERROR = "Unknown case: {case_id}"

TOKENS_PER_PRICE = 1_000_000
# https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-29).
# The keys are the token fields of LlmCall. The cache write is the 5 minute one.
# Haiku 5.5 costs more above 100,000 input tokens: no prompt here gets near that.
PRICES_USD_PER_MILLION_TOKENS = {
    "claude-haiku-5-5": {
        "input_tokens": Decimal("0.10"),
        "output_tokens": Decimal("0.50"),
        "cache_creation_input_tokens": Decimal("0.125"),
        "cache_read_input_tokens": Decimal("0.01"),
    },
    # The judge, and the models it can fall back to.
    "claude-sonnet-5-6": {
        "input_tokens": Decimal("2"),
        "output_tokens": Decimal("10"),
        "cache_creation_input_tokens": Decimal("2.50"),
        "cache_read_input_tokens": Decimal("0.10"),
    },
    "claude-sonnet-5-5": {
        "input_tokens": Decimal("2"),
        "output_tokens": Decimal("10"),
        "cache_creation_input_tokens": Decimal("2.50"),
        "cache_read_input_tokens": Decimal("0.10"),
    },
    "claude-sonnet-5": {
        "input_tokens": Decimal("2"),
        "output_tokens": Decimal("10"),
        "cache_creation_input_tokens": Decimal("2.50"),
        "cache_read_input_tokens": Decimal("0.20"),
    },
}

MODEL_RESPONSE_LOG = "model: component=%s stop_reason=%s input_tokens=%s output_tokens=%s latency_ms=%s cost_usd=%s"
MISSING_PRICE_LOG = "There is no price for the model %s"

# Prometheus adds _total to the counters.
CALLS_METRIC = "consorcio_llm_calls"
CALLS_METRIC_HELP = "Answers of the model."
TOKENS_METRIC = "consorcio_llm_tokens"
TOKENS_METRIC_HELP = "Tokens billed."
TOKEN_FIELDS_BY_TYPE = {
    "input": "input_tokens",
    "output": "output_tokens",
    "cache_write": "cache_creation_input_tokens",
    "cache_read": "cache_read_input_tokens",
}
COST_METRIC = "consorcio_llm_cost_usd"
COST_METRIC_HELP = "Cost in US dollars, as priced when each call was made."
UNPRICED_METRIC = "consorcio_llm_calls_without_price"
UNPRICED_METRIC_HELP = "Answers whose model had no price, so their cost is missing."
LATENCY_METRIC = "consorcio_llm_call_latency_seconds"
LATENCY_METRIC_HELP = "Seconds from the request to the answer, retries included."
LATENCY_BUCKETS_SECONDS = (0.5, 1, 2, 4, 8, 16, 32)
