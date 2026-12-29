from django.core.management.base import BaseCommand
from django.db import transaction

from incident_workflow.stages import Event
from incident_workflow.state_machine import apply_event, approve_responsible, open_workflow
from investigator.liability import ResponsibleParty
from investigator.models import Incident, PlumberReport
from portal import constants
from visit_coordinator import constants as visit_constants
from visit_coordinator.models import Visit
from visit_coordinator.slots import parse_slot

EVENTS_UP_TO_DECISION = (Event.START_SCHEDULING, Event.CONFIRM_VISIT, Event.RECEIVE_REPORT)


class Command(BaseCommand):
    help = "Create incidents in different stages, to try the screens."

    def handle(self, *args, **options):
        with transaction.atomic():
            create_incident_awaiting_a_reply()
            create_incident_awaiting_payment()
            create_incident_awaiting_acceptance()
            create_demo_workflow(constants.DEMO_TERRACE)
            create_incident_awaiting_decision()
            create_incident_with_payment_to_verify()
        self.stdout.write("Created 6 incidents. See them at:")
        self.stdout.write("  /administration/")
        for unit in (constants.DEMO_REPORTING_UNIT, constants.DEMO_INVOLVED_UNIT):
            self.stdout.write(f"  /units/{unit}/")


def create_demo_workflow(description):
    incident = Incident.objects.create(
        reporting_unit=constants.DEMO_REPORTING_UNIT, description=description
    )
    return open_workflow(incident, involved_units=(constants.DEMO_INVOLVED_UNIT,))


def apply_events(workflow, events):
    for event in events:
        workflow = apply_event(workflow, event)
    return workflow


def create_incident_awaiting_a_reply():
    workflow = apply_event(create_demo_workflow(constants.DEMO_LEAK), Event.START_SCHEDULING)
    Visit.objects.create(
        incident=workflow.incident,
        unit=constants.DEMO_REPORTING_UNIT,
        scheduled_slot=parse_slot(visit_constants.SAMPLE_SCHEDULED_SLOT),
    )


def create_incident_awaiting_payment():
    workflow = apply_events(create_demo_workflow(constants.DEMO_DAMP), EVENTS_UP_TO_DECISION)
    approve_responsible(workflow, ResponsibleParty.UNIT_OWNER, constants.DEMO_INVOLVED_UNIT)


def create_incident_awaiting_acceptance():
    workflow = apply_events(create_demo_workflow(constants.DEMO_DOWNPIPE), EVENTS_UP_TO_DECISION)
    workflow = approve_responsible(workflow, ResponsibleParty.BUILDING)
    apply_events(workflow, (Event.REGISTER_PAYMENT, Event.CONFIRM_VISIT, Event.COMPLETE_REPAIR))


def create_incident_awaiting_decision():
    workflow = apply_events(create_demo_workflow(constants.DEMO_CEILING), EVENTS_UP_TO_DECISION)
    PlumberReport.objects.create(
        incident=workflow.incident,
        inspected_unit=constants.DEMO_INVOLVED_UNIT,
        findings=constants.DEMO_FINDINGS,
    )


def create_incident_with_payment_to_verify():
    workflow = apply_events(create_demo_workflow(constants.DEMO_BEDROOM), EVENTS_UP_TO_DECISION)
    workflow = approve_responsible(workflow, ResponsibleParty.UNIT_OWNER, constants.DEMO_INVOLVED_UNIT)
    apply_event(workflow, Event.REPORT_PAYMENT)
