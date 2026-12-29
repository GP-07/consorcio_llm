"""Administration screens. There is no login: for local use only."""

import logging

import anthropic
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from pydantic import ValidationError

from ai.investigator.exceptions import UnexpectedStopReason
from incident_workflow.exceptions import TransitionNotAllowed
from incident_workflow.models import IncidentWorkflow
from investigator.exceptions import MissingConfiguration
from portal import administration, constants, forms, neighbor_view, services

logger = logging.getLogger(__name__)


def incident_list(request):
    workflows = (
        IncidentWorkflow.objects.select_related("incident")
        .prefetch_related("involved_units", "incident__visits__messages__tool_calls")
        .order_by("-id")
    )
    summaries = [administration.build_summary(workflow) for workflow in workflows]
    context = {
        "pending": [summary for summary in summaries if summary["pending"]],
        "others": [summary for summary in summaries if not summary["pending"]],
    }
    return render(request, "portal/administration_list.html", context)


def incident_detail(request, incident_id):
    error = ""
    if "failed" in request.GET:
        error = constants.INVESTIGATION_FAILED
    if "unconfigured" in request.GET:
        error = constants.INVESTIGATION_UNCONFIGURED
    return render_detail(request, read_workflow(incident_id), error=error)


@require_POST
def investigate(request, incident_id):
    workflow = read_workflow(incident_id)
    if not is_allowed(workflow, "investigate"):
        return HttpResponseForbidden()
    detail = redirect("administration_detail", incident_id=incident_id)
    try:
        services.investigate(anthropic.Anthropic(), workflow)
    except MissingConfiguration:
        detail["Location"] += "?unconfigured=1"
    except (anthropic.APIError, UnexpectedStopReason, ValidationError):
        logger.exception("Incident %s could not be investigated", incident_id)
        detail["Location"] += "?failed=1"
    return detail


@require_POST
def schedule_visit(request, incident_id):
    return submit(request, incident_id, "schedule_visit", forms.VisitForm, services.schedule_visit)


@require_POST
def load_report(request, incident_id):
    return submit(request, incident_id, "load_report", forms.PlumberReportForm, services.load_report)


@require_POST
def decide(request, incident_id):
    return submit(request, incident_id, "decide", forms.DecisionForm, services.decide)


@require_POST
def move(request, incident_id, action):
    workflow = read_workflow(incident_id)
    if action not in constants.EVENTS_BY_ACTION or not is_allowed(workflow, action):
        return HttpResponseForbidden()
    try:
        services.move_incident(workflow, constants.EVENTS_BY_ACTION[action], note="Administration")
    except TransitionNotAllowed:
        logger.info("Incident %s had already moved", incident_id)
    return redirect("administration_detail", incident_id=incident_id)


def submit(request, incident_id, action, form_class, service):
    workflow = read_workflow(incident_id)
    if not is_allowed(workflow, action):
        return HttpResponseForbidden()
    form = form_class(request.POST, prefix=action)
    if not form.is_valid():
        return render_detail(request, workflow, {action: form})
    try:
        with transaction.atomic():
            service(workflow, **form.cleaned_data)
    except TransitionNotAllowed:
        # It moved while the screen was open: it shows where it is now.
        logger.info("Incident %s had already moved", incident_id)
    return redirect("administration_detail", incident_id=incident_id)


def is_allowed(workflow, action):
    visit = neighbor_view.find_current_visit(workflow)
    return action in administration.read_allowed_actions(workflow, visit)


def render_detail(request, workflow, filled_forms=None, error=""):
    filled_forms = filled_forms or {}
    visit = neighbor_view.find_current_visit(workflow)
    reporting_unit = workflow.incident.reporting_unit
    context = administration.build_detail(workflow)
    context["visit_form"] = filled_forms.get("schedule_visit") or forms.VisitForm(
        prefix="schedule_visit", initial={"unit": visit.unit if visit else reporting_unit}
    )
    context["report_form"] = filled_forms.get("load_report") or forms.PlumberReportForm(
        prefix="load_report", initial={"inspected_unit": visit.unit if visit else reporting_unit}
    )
    context["decision_form"] = filled_forms.get("decide") or forms.DecisionForm(
        prefix="decide", initial=administration.read_decision_defaults(workflow)
    )
    context["error"] = error
    return render(request, "portal/administration_detail.html", context)


def read_workflow(incident_id):
    return get_object_or_404(IncidentWorkflow.objects.select_related("incident"), incident_id=incident_id)
