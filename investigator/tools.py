import json

from investigator import constants
from investigator.exceptions import ToolError
from investigator.models import PlumberReport


def get_plumber_report(incident_id):
    try:
        report = PlumberReport.objects.filter(incident_id=incident_id).latest("created_at")
    except PlumberReport.DoesNotExist as error:
        raise ToolError(constants.MISSING_PLUMBER_REPORT_ERROR.format(incident_id=incident_id)) from error
    return json.dumps(
        {"inspected_unit": report.inspected_unit, "findings": report.findings},
        ensure_ascii=False,
    )


TOOL_FUNCTIONS = {
    "get_plumber_report": get_plumber_report,
}
