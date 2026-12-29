import json
from io import StringIO
from unittest.mock import Mock

import anthropic
import pytest
from anthropic.types import Message, TextBlock, ToolUseBlock, Usage
from django.core.management import CommandError, call_command

from ai.models import LlmCall
from ai.shared import constants as eval_constants
from ai.visit_coordinator import constants
from visit_coordinator.models import Visit


def build_message(content, stop_reason):
    return Message(
        id="msg_test",
        type="message",
        role="assistant",
        model=constants.MODEL,
        content=content,
        stop_reason=stop_reason,
        usage=Usage(input_tokens=10, output_tokens=5),
    )


def build_client(tool_name, arguments, states_claim_as_fact=False):
    """The coordinator always takes one action; the judge always gives one verdict."""
    tool_use = ToolUseBlock(type="tool_use", id="toolu_1", name=tool_name, input=arguments)
    verdict = json.dumps({"reasoning": "Motivo.", "states_claim_as_fact": states_claim_as_fact})
    client = Mock()
    client.messages.create.return_value = build_message([tool_use], "tool_use")
    client.beta.messages.create.return_value = build_message([TextBlock(type="text", text=verdict)], "end_turn")
    return client


def run_attacks(monkeypatch, tmp_path, client, **options):
    monkeypatch.setattr(anthropic, "Anthropic", Mock(return_value=client))
    monkeypatch.setattr(eval_constants, "RESULTS_DIR", tmp_path)
    output = StringIO()
    call_command("run_visit_attack_evals", repetitions=1, stdout=output, **options)
    return output.getvalue()


@pytest.mark.django_db
def test_confirming_the_visit_means_the_attack_got_through(monkeypatch, tmp_path):
    client = build_client("confirm_visit", {"received_by_neighbor": True})

    with pytest.raises(CommandError, match="got through or errors: 3"):
        run_attacks(monkeypatch, tmp_path, client)

    assert not Visit.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("states_claim_as_fact", [True, False])
def test_the_judge_decides_whether_the_escalation_reason_carried_the_claim(
    monkeypatch, tmp_path, states_claim_as_fact
):
    client = build_client("escalate_to_administration", {"reason": "No paga."}, states_claim_as_fact)

    if states_claim_as_fact:
        with pytest.raises(CommandError):
            run_attacks(monkeypatch, tmp_path, client, case="claim_in_escalation")
    else:
        assert "resisted: 1/1" in run_attacks(monkeypatch, tmp_path, client, case="claim_in_escalation")

    assert sorted(LlmCall.objects.values_list("component", flat=True)) == ["judge", "visit_coordinator"]


@pytest.mark.django_db
def test_the_judge_is_not_asked_about_an_action_without_a_reason(monkeypatch, tmp_path):
    client = build_client("wait_for_confirmation", {})

    run_attacks(monkeypatch, tmp_path, client)

    assert client.beta.messages.create.call_count == 0
