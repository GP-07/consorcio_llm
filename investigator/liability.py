"""Who pays is decided here, by the building's rules, never by the model."""

import os
from dataclasses import dataclass
from datetime import date
from enum import Enum

from ai.investigator.schema import Cause
from investigator import constants
from investigator.exceptions import MissingConfiguration


class ResponsibleParty(str, Enum):
    UNIT_OWNER = "unit_owner"
    BUILDING = "building"
    BUILDER = "builder"
    INSUFFICIENT_INFORMATION = "insufficient_information"


@dataclass
class LiabilityProposal:
    responsible: ResponsibleParty
    responsible_unit: str | None = None


def propose_liability(findings, building_age_years):
    if findings.cause == Cause.OWNER_MODIFICATION_OR_MISUSE and findings.owner_unit:
        return LiabilityProposal(ResponsibleParty.UNIT_OWNER, findings.owner_unit)
    if findings.cause == Cause.ORIGINAL_INSTALLATION_WEAR:
        return LiabilityProposal(ResponsibleParty.BUILDING)
    if findings.cause == Cause.CONSTRUCTION_DEFECT:
        if building_age_years <= constants.CONSTRUCTION_DEFECT_PERIOD_YEARS:
            return LiabilityProposal(ResponsibleParty.BUILDER)
        return LiabilityProposal(ResponsibleParty.BUILDING)
    return LiabilityProposal(ResponsibleParty.INSUFFICIENT_INFORMATION)


def read_building_completion_date():
    value = os.environ.get(constants.BUILDING_COMPLETION_DATE_VARIABLE)
    if not value:
        raise MissingConfiguration(constants.MISSING_COMPLETION_DATE_ERROR)
    return date.fromisoformat(value)


def count_completed_years(start_date, end_date):
    had_anniversary = (end_date.month, end_date.day) >= (start_date.month, start_date.day)
    return end_date.year - start_date.year - (0 if had_anniversary else 1)
