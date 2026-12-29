"""Plumber reports of a given age."""

from datetime import timedelta

from django.utils import timezone

from investigator.models import Incident, PlumberReport


def add_report(incident, inspected_unit, findings, days_ago=0):
    report = PlumberReport.objects.create(incident=incident, inspected_unit=inspected_unit, findings=findings)
    created_at = timezone.now() - timedelta(days=days_ago)
    PlumberReport.objects.filter(pk=report.pk).update(created_at=created_at)


def add_report_of_another_incident(inspected_unit, findings, days_ago=0):
    other = Incident.objects.create(reporting_unit=inspected_unit, description="Otro.")
    add_report(other, inspected_unit, findings, days_ago)
