from anthropic import transform_schema

from ai.investigator.schema import InvestigationFindings

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 4096
MODEL_RESPONSE_LOG = "model: stop_reason=%s input_tokens=%s output_tokens=%s"

OUTPUT_CONFIG = {
    "format": {"type": "json_schema", "schema": transform_schema(InvestigationFindings)},
}
