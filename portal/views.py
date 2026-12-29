"""Neighbor screens. There is no login: the unit comes in the address, for local use only."""

import logging

import anthropic
from django.db.models import Q
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from incident_workflow.exceptions import TransitionNotAllowed
from incident_workflow.models import IncidentWorkflow
from incident_workflow.stages import Event
from incident_workflow.visibility import can_see_incident
from portal import constants, neighbor_view, services

logger = logging.getLogger(__name__)


def incident_list(request, unit):
    unit = unit.upper()
    workflows = (
        IncidentWorkflow.objects.filter(Q(incident__reporting_unit=unit) | Q(involved_units__unit=unit))
        .select_related("incident")
        .distinct()
        .order_by("-id")
    )
    incidents = [neighbor_view.build_incident_context(workflow, unit) for workflow in workflows]
    return render(request, "portal/incident_list.html", {"unit": unit, "incidents": incidents})


def incident_detail(request, unit, incident_id):
    unit = unit.upper()
    workflow = read_workflow_for_unit(unit, incident_id)
    context = neighbor_view.build_incident_context(workflow, unit)
    context["error"] = constants.MESSAGE_FAILED if "failed" in request.GET else ""
    context["max_length"] = constants.MAX_MESSAGE_LENGTH
    return render(request, "portal/incident_detail.html", context)


@require_POST
def reply(request, unit, incident_id):
    unit = unit.upper()
    workflow = read_workflow_for_unit(unit, incident_id)
    visit = neighbor_view.find_current_visit(workflow)
    if not neighbor_view.awaits_reply(workflow, unit, visit):
        return HttpResponseForbidden()
    text = request.POST.get("text", "").strip()[: constants.MAX_MESSAGE_LENGTH]
    detail = redirect("incident_detail", unit=unit, incident_id=incident_id)
    if not text:
        return detail
    try:
        services.answer_neighbor(anthropic.Anthropic(), workflow, visit, text)
    except anthropic.APIError:
        logger.exception("The message of unit %s could not be processed", unit)
        detail["Location"] += "?failed=1"
    return detail


@require_POST
def pay(request, unit, incident_id):
    unit = unit.upper()
    workflow = read_workflow_for_unit(unit, incident_id)
    if not neighbor_view.can_pay(workflow, unit):
        return HttpResponseForbidden()
    # The neighbor only says it was paid: the administration has to confirm it.
    return move_and_show(workflow, unit, Event.REPORT_PAYMENT)


@require_POST
def accept_repair(request, unit, incident_id):
    unit = unit.upper()
    workflow = read_workflow_for_unit(unit, incident_id)
    if not neighbor_view.can_accept_repair(workflow, unit):
        return HttpResponseForbidden()
    return move_and_show(workflow, unit, Event.ACCEPT_REPAIR)


@require_POST
def disagree(request, unit, incident_id):
    unit = unit.upper()
    workflow = read_workflow_for_unit(unit, incident_id)
    visit = neighbor_view.find_current_visit(workflow)
    if not neighbor_view.can_disagree(workflow, unit, visit):
        return HttpResponseForbidden()
    return move_and_show(workflow, unit, Event.DISAGREE)


def move_and_show(workflow, unit, event):
    try:
        services.move_incident(workflow, event, note=f"Unit {unit}")
    except TransitionNotAllowed:
        # It moved while the neighbor was looking: the screen shows where it is now.
        logger.info("Incident %s had already moved", workflow.incident_id)
    return redirect("incident_detail", unit=unit, incident_id=workflow.incident_id)


def read_workflow_for_unit(unit, incident_id):
    workflow = IncidentWorkflow.objects.select_related("incident").filter(incident_id=incident_id).first()
    # The same answer whether it does not exist or belongs to others.
    if workflow is None or not can_see_incident(workflow, unit):
        raise Http404
    return workflow
