from django.core.management.base import BaseCommand

from investigator.models import Incident, PlumberReport


class Command(BaseCommand):
    help = "Create a sample incident with its plumber report."

    def handle(self, *args, **options):
        incident = Incident.objects.create(reporting_unit="3B", description="El techo del baño gotea.")
        PlumberReport.objects.create(
            incident=incident,
            inspected_unit="4B",
            findings="Pérdida en el desagüe de la ducha del 4B. El agua filtra al techo del 3B.",
        )
        self.stdout.write(f"Created incident {incident.id}")
