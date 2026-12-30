"""Strict evidence validation tests for WP-01. Run with pytest tests/test_validation.py -v."""

import copy
import json
from pathlib import Path

import pytest

from bin.run_real_cases import _run_engine

from engine.validation import (
    EvidenceValidationError,
    assert_valid_evidence,
    validate_evidence,
)

ROOT = Path(__file__).resolve().parents[1]


def valid_evidence():
    return {
        "case_id": "TEST-VALID-001",
        "taxpayer_name": "Anonymized",
        "taxpayer_age": 34,
        "age_bracket": "general",
        "classified_income": {
            "head_1_salary": [
                {"source": "Form 16", "gross_salary": 750000, "employer": "Employer-A", "tan": "ANON-TAN"}
            ],
            "head_2_house_property": [],
            "head_3_business": [],
            "head_4_capital_gains": [],
            "head_5_other_sources": [
                {"source": "AIS", "category": "interest_fd", "amount": 1200, "description": "FD interest"}
            ],
        },
        "evidence_integrity_checks_passed": True,
        "income_classification_complete": True,
        "tds_credits_from_26AS": [
            {"tan": "ANON-TAN", "section": "192", "amount": 45000, "employer": "Employer-A"}
        ],
        "advance_tax_paid": 0,
        "self_assessment_tax_paid": 0,
        "regime_chosen": "new_regime",
        "return_filed_date": "2025-07-15",
        "due_date": "2025-07-31",
        "income_type": "salary_only",
    }


def case_evidence(relative_path):
    case = json.loads((ROOT / relative_path).read_text(encoding="utf-8"))
    evidence = dict(case["evidence"])
    taxpayer = case.get("taxpayer", {})
    if "age" in taxpayer and "taxpayer_age" not in evidence:
        evidence["taxpayer_age"] = taxpayer["age"]
    if "age_bracket" in taxpayer and "age_bracket" not in evidence:
        evidence["age_bracket"] = taxpayer["age_bracket"]
    evidence["case_id"] = case.get("case_id", "")
    evidence["taxpayer_name"] = taxpayer.get("name", "Taxpayer")
    return evidence


def test_valid_evidence_is_accepted():
    assert validate_evidence(valid_evidence()) == []
    assert_valid_evidence(valid_evidence())


def test_unknown_top_level_field_is_rejected():
    evidence = valid_evidence()
    evidence["gross_sallary"] = 750000
    assert any(i.path == "gross_sallary" and i.code == "unknown_field"
               for i in validate_evidence(evidence))


def test_unknown_nested_income_field_is_rejected():
    evidence = valid_evidence()
    evidence["classified_income"]["head_1_salary"][0]["gross_sallary"] = 750000
    assert any(i.path.endswith(".gross_sallary") and i.code == "unknown_field"
               for i in validate_evidence(evidence))


@pytest.mark.parametrize("bad_value", [True, float("nan"), float("inf"), "750000", None])
def test_salary_must_be_finite_numeric_and_not_boolean(bad_value):
    evidence = valid_evidence()
    evidence["classified_income"]["head_1_salary"][0]["gross_salary"] = bad_value
    assert any(i.path.endswith(".gross_salary") and i.code == "invalid_number"
               for i in validate_evidence(evidence))


def test_negative_salary_is_rejected():
    evidence = valid_evidence()
    evidence["classified_income"]["head_1_salary"][0]["gross_salary"] = -1
    assert any(i.code == "negative_amount" for i in validate_evidence(evidence))


def test_invalid_calendar_date_is_rejected():
    evidence = valid_evidence()
    evidence["return_filed_date"] = "2025-02-30"
    assert any(i.path == "return_filed_date" and i.code == "invalid_date"
               for i in validate_evidence(evidence))


def test_non_object_root_is_rejected():
    issues = validate_evidence(["not", "an", "object"])
    assert len(issues) == 1
    assert issues[0].code == "type_error"


def test_validation_does_not_mutate_input():
    evidence = valid_evidence()
    before = copy.deepcopy(evidence)
    validate_evidence(evidence)
    assert evidence == before


@pytest.mark.parametrize("relative_path", [
    "cases/real/RC-0001.json",
    "engine/cases/synthetic_001.json",
])
def test_existing_case_evidence_passes_validation(relative_path):
    assert validate_evidence(case_evidence(relative_path)) == []


def test_assert_valid_evidence_raises_structured_error():
    evidence = valid_evidence()
    evidence["unexpected"] = 1
    with pytest.raises(EvidenceValidationError) as exc:
        assert_valid_evidence(evidence)
    assert exc.value.issues[0].code == "unknown_field"



def test_real_case_runner_rejects_invalid_evidence_at_same_boundary():
    case = json.loads((ROOT / "cases/real/RC-0001.json").read_text(encoding="utf-8"))
    case["evidence"]["unexpected_runner_field"] = "must be rejected"
    snapshot, error = _run_engine(case)
    assert snapshot == {}
    assert error is not None
    assert "unexpected_runner_field" in error


def test_real_case_runner_accepts_valid_rc0001():
    case = json.loads((ROOT / "cases/real/RC-0001.json").read_text(encoding="utf-8"))
    snapshot, error = _run_engine(case)
    assert error is None
    assert snapshot
