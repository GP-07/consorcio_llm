import json
import logging
from dataclasses import dataclass, field

from investigator import constants, tools
from investigator.exceptions import ToolError, UnexpectedStopReason
from investigator.schemas import InvestigationFindings

logger = logging.getLogger(__name__)


@dataclass
class InvestigationResult:
    findings: InvestigationFindings
    reached_call_limit: bool
    tool_calls: list[str] = field(default_factory=list)


def run_investigation(client, incident):
    messages = [{"role": "user", "content": build_investigation_content(incident)}]
    response = call_model(client, messages, constants.TOOL_CHOICE_AUTO)
    model_calls = 1
    tool_calls = []

    while response.stop_reason == "tool_use" and model_calls < constants.MAX_MODEL_CALLS:
        tool_calls += [block.name for block in response.content if block.type == "tool_use"]
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": run_requested_tools(response.content)})
        model_calls += 1
        if model_calls < constants.MAX_MODEL_CALLS:
            tool_choice = constants.TOOL_CHOICE_AUTO
        else:
            logger.warning(constants.CALL_LIMIT_LOG, incident.id, constants.MAX_MODEL_CALLS)
            messages.append({"role": "system", "content": constants.LAST_CALL_NOTICE})
            tool_choice = constants.TOOL_CHOICE_NONE
        response = call_model(client, messages, tool_choice)

    return InvestigationResult(
        parse_findings(response),
        reached_call_limit=model_calls >= constants.MAX_MODEL_CALLS,
        tool_calls=tool_calls,
    )


def parse_findings(response):
    if response.stop_reason != "end_turn":
        raise UnexpectedStopReason(response.stop_reason)
    text = "".join(block.text for block in response.content if block.type == "text")
    return InvestigationFindings.model_validate_json(text)


def build_investigation_content(incident):
    incident_data = {
        "incident_id": incident.id,
        "reporting_unit": incident.reporting_unit,
        "neighbor_report": incident.description,
    }
    return [
        {"type": "text", "text": constants.INVESTIGATION_PROMPT},
        {"type": "text", "text": json.dumps(incident_data, ensure_ascii=False)},
    ]


def call_model(client, messages, tool_choice):
    response = client.messages.create(
        model=constants.MODEL,
        max_tokens=constants.MAX_TOKENS,
        system=constants.SYSTEM_PROMPT,
        tools=constants.TOOL_DEFINITIONS,
        tool_choice=tool_choice,
        output_config=constants.OUTPUT_CONFIG,
        messages=messages,
    )
    logger.info(
        constants.MODEL_RESPONSE_LOG,
        response.stop_reason,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return response


def run_requested_tools(content):
    return [run_tool(block) for block in content if block.type == "tool_use"]


def run_tool(tool_use_block):
    tool_function = tools.TOOL_FUNCTIONS[tool_use_block.name]
    try:
        output = tool_function(**tool_use_block.input)
        is_error = False
    except ToolError as error:
        output = str(error)
        is_error = True
    logger.info(constants.TOOL_CALL_LOG, tool_use_block.name, tool_use_block.input, is_error, output)
    return {
        "type": "tool_result",
        "tool_use_id": tool_use_block.id,
        "content": output,
        "is_error": is_error,
    }
