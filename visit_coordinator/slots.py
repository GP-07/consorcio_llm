"""Slots travel as local-time text between the model and the database."""

from datetime import datetime

from django.utils import timezone

from visit_coordinator import constants


def format_slot(value):
    return timezone.localtime(value).strftime(constants.SLOT_FORMAT)


def parse_slot(text):
    return timezone.make_aware(datetime.strptime(text, constants.SLOT_FORMAT))
