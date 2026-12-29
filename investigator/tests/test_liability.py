from datetime import date

import pytest

from investigator.exceptions import MissingConfiguration
from investigator.liability import (
    LiabilityProposal,
    count_completed_years,
    propose_liability,
    read_building_completion_date,
)
from ai.investigator.schema import Cause, InvestigationFindings
from investigator.liability import ResponsibleParty


def build_findings(cause, owner_unit=None):
    return InvestigationFindings(
        cause=cause, owner_unit=owner_unit, explanation="", evidence=[], missing_information=[]
    )


@pytest.mark.parametrize(
    "building_age_years, responsible",
    [(10, ResponsibleParty.BUILDER), (11, ResponsibleParty.BUILDING)],
)
def test_builder_pays_a_defect_up_to_the_tenth_year_inclusive(building_age_years, responsible):
    proposal = propose_liability(build_findings(Cause.CONSTRUCTION_DEFECT), building_age_years)

    assert proposal == LiabilityProposal(responsible)


@pytest.mark.parametrize("building_age_years", [1, 10, 11])
def test_wear_is_paid_by_the_building_at_any_age(building_age_years):
    proposal = propose_liability(build_findings(Cause.ORIGINAL_INSTALLATION_WEAR), building_age_years)

    assert proposal == LiabilityProposal(ResponsibleParty.BUILDING)


def test_owner_pays_for_what_the_owner_did():
    findings = build_findings(Cause.OWNER_MODIFICATION_OR_MISUSE, owner_unit="4B")

    assert propose_liability(findings, 3) == LiabilityProposal(ResponsibleParty.UNIT_OWNER, "4B")


@pytest.mark.parametrize("cause", [Cause.UNKNOWN, Cause.OWNER_MODIFICATION_OR_MISUSE])
def test_nobody_is_charged_without_a_cause_and_an_owner(cause):
    proposal = propose_liability(build_findings(cause), 3)

    assert proposal == LiabilityProposal(ResponsibleParty.INSUFFICIENT_INFORMATION)


@pytest.mark.parametrize(
    "end_date, years",
    [(date(2030, 6, 14), 9), (date(2030, 6, 15), 10), (date(2031, 6, 14), 10), (date(2031, 6, 15), 11)],
)
def test_counts_completed_years(end_date, years):
    assert count_completed_years(date(2020, 6, 15), end_date) == years


def test_reads_the_completion_date_from_the_environment(monkeypatch):
    monkeypatch.setenv("BUILDING_COMPLETION_DATE", "2020-06-15")

    assert read_building_completion_date() == date(2020, 6, 15)


def test_does_not_guess_a_missing_completion_date(monkeypatch):
    monkeypatch.delenv("BUILDING_COMPLETION_DATE", raising=False)

    with pytest.raises(MissingConfiguration):
        read_building_completion_date()
