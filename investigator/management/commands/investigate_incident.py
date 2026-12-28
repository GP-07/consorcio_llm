import anthropic
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from investigator import constants
from investigator.agent import run_investigation
from investigator.exceptions import MissingConfiguration
from investigator.liability import (
    count_completed_years,
    propose_liability,
    read_building_completion_date,
)
from investigator.models import Incident


class Command(BaseCommand):
    help = "Investigate the latest incident with the agent loop."

    def handle(self, *args, **options):
        try:
            completion_date = read_building_completion_date()
        except MissingConfiguration as error:
            raise CommandError(str(error)) from error
        client = anthropic.Anthropic()
        incident = Incident.objects.latest("created_at")
        result = run_investigation(client, incident)
        building_age_years = count_completed_years(completion_date, timezone.localdate(incident.created_at))
        proposal = propose_liability(result.findings, building_age_years)

        self.stdout.write("--- Findings (model)")
        if result.reached_call_limit:
            self.stdout.write(constants.CALL_LIMIT_WARNING)
        self.stdout.write(result.findings.model_dump_json(indent=2))
        self.stdout.write(f"--- Proposal (building rules, age {building_age_years} years)")
        self.stdout.write(f"responsible: {proposal.responsible.value}")
        self.stdout.write(f"responsible_unit: {proposal.responsible_unit}")
