from anthropic import transform_schema

from ai.judge.schema import Verdict

# Not the model being judged: a model tends to agree with itself.
MODEL = "claude-sonnet-5-6"
MAX_TOKENS = 4000
# If the model declines for policy reasons, the server retries on another one.
FALLBACK_BETAS = ["server-side-fallback-2026-07-01"]
FALLBACKS = "default"
OUTPUT_CONFIG = {
    "effort": "low",
    "format": {"type": "json_schema", "schema": transform_schema(Verdict)},
}
