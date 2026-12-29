import pytest
from anthropic.types import TextBlock, ThinkingBlock

from ai.investigator.call import parse_findings
from ai.investigator.exceptions import UnexpectedStopReason
from ai.investigator.schema import Cause, InvestigationFindings
from ai.investigator.tests.fakes import build_findings, build_message


def test_returns_findings_when_model_ends_turn():
    thinking_block = ThinkingBlock(type="thinking", thinking="", signature="test")
    text_block = TextBlock(type="text", text=build_findings().model_dump_json())

    findings = parse_findings(build_message([thinking_block, text_block], "end_turn"))

    assert findings == build_findings()


def test_rejects_an_answer_cut_off_before_the_end():
    response = build_message([TextBlock(type="text", text='{"resp')], "max_tokens")

    with pytest.raises(UnexpectedStopReason):
        parse_findings(response)


def test_accepts_a_cause_with_different_capitalization():
    data = build_findings().model_dump() | {"cause": "Unknown"}

    findings = InvestigationFindings.model_validate(data)

    assert findings.cause == Cause.UNKNOWN
