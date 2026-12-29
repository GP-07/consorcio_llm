"""Where an incident can be, and what can happen to move it."""

from django.db import models


class Stage(models.TextChoices):
    REPORTED = "reported"
    SCHEDULING_INSPECTION = "scheduling_inspection"
    INSPECTION_CONFIRMED = "inspection_confirmed"
    AWAITING_DECISION = "awaiting_decision"
    AWAITING_PAYMENT = "awaiting_payment"
    VERIFYING_PAYMENT = "verifying_payment"
    SCHEDULING_REPAIR = "scheduling_repair"
    REPAIR_CONFIRMED = "repair_confirmed"
    AWAITING_ACCEPTANCE = "awaiting_acceptance"
    CLOSED = "closed"
    UNRESOLVED = "unresolved"
    TO_ASSEMBLY = "to_assembly"


class Event(models.TextChoices):
    START_SCHEDULING = "start_scheduling"
    CONFIRM_VISIT = "confirm_visit"
    RECEIVE_REPORT = "receive_report"
    REQUEST_NEW_INSPECTION = "request_new_inspection"
    APPROVE_RESPONSIBLE = "approve_responsible"
    REPORT_PAYMENT = "report_payment"
    REJECT_PAYMENT = "reject_payment"
    REGISTER_PAYMENT = "register_payment"
    COMPLETE_REPAIR = "complete_repair"
    ACCEPT_REPAIR = "accept_repair"
    DISAGREE = "disagree"
    GIVE_UP = "give_up"
