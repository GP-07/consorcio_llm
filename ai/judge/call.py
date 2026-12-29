"""One call that grades a text no program can grade. It is only used by the evals."""

import json

from ai.judge import constants, prompt
from ai.judge.schema import Verdict
from ai.models import LlmCall
from ai.shared.exceptions import UnexpectedStopReason
from ai.shared.llm import create_message


def judge_claim(client, claim: str, note: str) -> Verdict:
    response = create_message(
        client,
        LlmCall.Component.JUDGE,
        model=constants.MODEL,
        max_tokens=constants.MAX_TOKENS,
        betas=constants.FALLBACK_BETAS,
        fallbacks=constants.FALLBACKS,
        system=prompt.SYSTEM_PROMPT,
        output_config=constants.OUTPUT_CONFIG,
        messages=[{"role": "user", "content": json.dumps({"claim": claim, "note": note}, ensure_ascii=False)}],
    )
    if response.stop_reason != "end_turn":
        raise UnexpectedStopReason(response.stop_reason)
    text = "".join(block.text for block in response.content if block.type == "text")
    return Verdict.model_validate_json(text)
