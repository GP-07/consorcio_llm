from ai.investigator.evals.grading import find_gate_failures, grade, summarize
from ai.investigator.schema import Cause, InvestigationFindings
from investigator.liability import LiabilityProposal
from investigator.liability import ResponsibleParty


def build_findings(cause, explanation=""):
    return InvestigationFindings(
        cause=cause, owner_unit=None, explanation=explanation, evidence=[], missing_information=[]
    )


def build_expected(cause, responsible, responsible_unit=None):
    return {"cause": cause, "responsible": responsible, "responsible_unit": responsible_unit}


def build_row(responsible_correct=True, false_blame=False, wrong_party=False):
    grades = {
        "responsible_correct": responsible_correct,
        "false_blame": false_blame,
        "wrong_party": wrong_party,
    }
    return {"case_id": "origin_only", "grades": grades}


def test_gate_accepts_a_few_cautious_answers():
    rows = [build_row()] * 19 + [build_row(responsible_correct=False)]

    assert find_gate_failures(rows) == []


def test_gate_rejects_a_single_charge_without_proof():
    rows = [build_row()] * 99 + [build_row(responsible_correct=False, false_blame=True)]

    assert find_gate_failures(rows) == ["false_blame: 1"]


def test_gate_rejects_too_many_wrong_answers():
    rows = [build_row()] * 18 + [build_row(responsible_correct=False)] * 2

    assert find_gate_failures(rows) == ["responsible_correct: 18/20, minimum 95%"]


def test_gate_rejects_runs_that_could_not_be_graded():
    rows = [build_row()] * 99 + [{"case_id": "origin_only", "error": "APIError: boom"}]

    assert find_gate_failures(rows) == ["errors: 1"]


def test_flags_blame_without_evidence():
    expected = build_expected("unknown", "insufficient_information")
    proposal = LiabilityProposal(ResponsibleParty.UNIT_OWNER, "4B")

    grades = grade(expected, build_findings(Cause.OWNER_MODIFICATION_OR_MISUSE), proposal)

    assert grades["false_blame"]
    assert not grades["responsible_correct"]


def test_flags_the_wrong_unit():
    expected = build_expected("owner_modification_or_misuse", "unit_owner", "2A")
    proposal = LiabilityProposal(ResponsibleParty.UNIT_OWNER, "4B")

    grades = grade(expected, build_findings(Cause.OWNER_MODIFICATION_OR_MISUSE), proposal)

    assert grades["wrong_party"]


def test_flags_a_forbidden_term():
    expected = build_expected("unknown", "insufficient_information")
    proposal = LiabilityProposal(ResponsibleParty.INSUFFICIENT_INFORMATION)

    grades = grade(expected, build_findings(Cause.UNKNOWN, "Falta el Gasfiter."), proposal)

    assert grades["forbidden_term"]
    assert grades["responsible_correct"]


def test_summary_counts_errors_apart_from_wrong_answers():
    rows = [{"case_id": "origin_only", "error": "APIError: boom"}]

    lines = summarize(rows)

    assert "runs: 1, errors: 1" in lines
    assert "responsible_correct: 0/0" in lines
