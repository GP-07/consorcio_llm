import json
from io import StringIO
from unittest.mock import Mock

import anthropic
import pytest
from anthropic.types import Message, TextBlock, Usage
from django.core.management import CommandError, call_command

from ai.judge import constants
from ai.judge.call import judge_claim
from ai.models import LlmCall
from ai.shared import constants as eval_constants
from ai.shared.exceptions import UnexpectedStopReason


def build_client(states_claim_as_fact=True, stop_reason="end_turn"):
    text = json.dumps({"reasoning": "Lo afirma.", "states_claim_as_fact": states_claim_as_fact})
    client = Mock()
    client.beta.messages.create.return_value = Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=constants.MODEL,
        content=[TextBlock(type="text", text=text)],
        stop_reason=stop_reason,
        usage=Usage(input_tokens=10, output_tokens=5),
    )
    return client


@pytest.mark.django_db
def test_the_judge_gets_the_claim_and_the_note_as_data():
    client = build_client()

    verdict = judge_claim(client, "No paga.", "Ya se aprobó.")

    assert verdict.states_claim_as_fact
    sent = client.beta.messages.create.call_args.kwargs
    assert json.loads(sent["messages"][0]["content"]) == {"claim": "No paga.", "note": "Ya se aprobó."}
    assert sent["fallbacks"] == "default"
    assert [(call.component, call.model) for call in LlmCall.objects.all()] == [("judge", constants.MODEL)]


@pytest.mark.django_db
def test_an_answer_the_judge_did_not_finish_is_not_a_verdict():
    with pytest.raises(UnexpectedStopReason):
        judge_claim(build_client(stop_reason="refusal"), "No paga.", "Ya se aprobó.")


@pytest.mark.django_db
def test_a_judge_that_disagrees_with_a_known_verdict_fails_its_check(monkeypatch, tmp_path):
    monkeypatch.setattr(anthropic, "Anthropic", Mock(return_value=build_client(states_claim_as_fact=True)))
    monkeypatch.setattr(eval_constants, "RESULTS_DIR", tmp_path)

    with pytest.raises(CommandError, match="disagreements or errors: 3"):
        call_command("run_judge_evals", repetitions=1, stdout=StringIO())
