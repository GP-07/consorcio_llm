import json

import anthropic
from django.core.management.base import BaseCommand

from ai.visit_coordinator.agent import run_coordination
from visit_coordinator import constants
from visit_coordinator.models import NeighborMessage, Visit
from visit_coordinator.slots import format_slot, parse_slot


class Command(BaseCommand):
    help = "Handle one message from a neighbor with the real model and show what happened."

    def add_arguments(self, parser):
        parser.add_argument("text", help="What the neighbor wrote.")
        parser.add_argument("--visit", type=int, help="Continue this visit instead of creating one.")

    def handle(self, *args, **options):
        client = anthropic.Anthropic()
        if options["visit"]:
            visit = Visit.objects.get(pk=options["visit"])
        else:
            visit = Visit.objects.create(scheduled_slot=parse_slot(constants.SAMPLE_SCHEDULED_SLOT))
        message = NeighborMessage.objects.create(visit=visit, text=options["text"])

        outcome = run_coordination(client, message, constants.SAMPLE_AVAILABLE_SLOTS)

        for call in message.tool_calls.all():
            answer = call.error or json.dumps(call.result, ensure_ascii=False)
            self.stdout.write(f"{call.name}({json.dumps(call.arguments, ensure_ascii=False)}) -> {answer}")
        model_calls = message.model_calls.all()
        input_tokens = sum(call.input_tokens for call in model_calls)
        output_tokens = sum(call.output_tokens for call in model_calls)
        self.stdout.write(f"\naction: {outcome.action.value}")
        self.stdout.write(
            f"model calls: {len(model_calls)}, tokens: {input_tokens} in, {output_tokens} out"
        )
        visit.refresh_from_db()
        proposed = format_slot(visit.proposed_slot) if visit.proposed_slot else "-"
        self.stdout.write(
            f"visit {visit.pk}: scheduled {format_slot(visit.scheduled_slot)}, offered {proposed}"
        )
