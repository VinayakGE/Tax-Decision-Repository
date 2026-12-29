"""
Strict validation boundary for Jarviz's normalized evidence input.

This module validates the evidence dictionary consumed by the current rule
pipeline. It intentionally does not validate legal eligibility or reconcile
documents; those are separate work packages.

Unknown fields and malformed numeric values are rejected before rule execution.
"""

from dataclasses import dataclass
from datetime import date
import math
import re
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class ValidationIssue:
    path: str
    code: str
    message: str


class EvidenceValidationError(ValueError):
    """Raised when normalized evidence cannot safely enter rule execution."""

    def __init__(self, issues: List[ValidationIssue]):
        self.issues = issues
        details = "; ".join(f"{i.path}: {i.message}" for i in issues)
        super().__init__(f"Evidence validation failed: {details}")


# Keys accepted by the current Jarviz pipeline and rule implementations.
_TOP_LEVEL_FIELDS = {
    "case_id", "taxpayer_name", "taxpayer_age", "age_bracket",
    "classified_income", "evidence_integrity_checks_passed",
    "income_classification_complete", "tds_credits_from_26AS",
    "advance_tax_paid", "self_assessment_tax_paid", "regime_chosen",
    "return_filed_date", "due_date", "income_type",
    "basic_salary", "hra_actual", "rent_paid", "city_type",
    "investments_80C", "nps_contribution_80ccd1b",
    "deduction_80d_self_premium", "deduction_80d_parents_premium",
    "parent_age_bracket", "total_tax_due", "tds_credit_from_26AS",
    "total_income", "taxable_income_old_regime",
    "taxable_income_new_regime",
}

_INCOME_HEADS = {
    "head_1_salary", "head_2_house_property", "head_3_business",
    "head_4_capital_gains", "head_5_other_sources",
}

_INCOME_ITEM_FIELDS = {
    "source", "gross_salary", "employer", "tan", "amount",
    "annual_value", "section", "transaction_date", "category",
    "nature", "description", "code", "gross_receipts_bank", "gross_receipts_cash",
    "presumptive_income", "method", "note",
}

_TDS_FIELDS = {"tan", "section", "amount", "employer", "deductor"}
_AMOUNT_FIELDS = {
    "gross_salary", "amount", "annual_value", "gross_receipts_bank",
    "gross_receipts_cash", "presumptive_income", "advance_tax_paid",
    "self_assessment_tax_paid", "basic_salary", "hra_actual", "rent_paid",
    "investments_80C", "nps_contribution_80ccd1b",
    "deduction_80d_self_premium", "deduction_80d_parents_premium",
    "total_tax_due", "tds_credit_from_26AS", "total_income",
    "taxable_income_old_regime", "taxable_income_new_regime",
}
_OPTIONAL_NULLABLE_AMOUNT_FIELDS = {
    "basic_salary", "hra_actual", "rent_paid", "investments_80C",
    "nps_contribution_80ccd1b", "deduction_80d_self_premium",
    "deduction_80d_parents_premium",
}
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _finite_number(value: Any) -> bool:
    # bool subclasses int in Python and must not pass numeric validation.
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_evidence(evidence: Any) -> List[ValidationIssue]:
    """
    Return all structural/type/value issues in normalized Jarviz evidence.

    A clean result is an empty list. This function does not mutate the input.
    """
    issues: List[ValidationIssue] = []

    def add(path: str, code: str, message: str) -> None:
        issues.append(ValidationIssue(path=path, code=code, message=message))

    if not isinstance(evidence, dict):
        return [ValidationIssue("evidence", "type_error", "expected an object")]

    for key in evidence:
        if key not in _TOP_LEVEL_FIELDS:
            add(key, "unknown_field", "unknown evidence field")

    for key in _AMOUNT_FIELDS:
        if key not in evidence:
            continue
        value = evidence[key]
        if value is None and key in _OPTIONAL_NULLABLE_AMOUNT_FIELDS:
            continue
        if not _finite_number(value):
            add(key, "invalid_number", "must be a finite number (booleans are not numbers)")
        elif value < 0:
            add(key, "negative_amount", "must not be negative")

    if "taxpayer_age" in evidence:
        age = evidence["taxpayer_age"]
        if not isinstance(age, int) or isinstance(age, bool) or age < 0:
            add("taxpayer_age", "invalid_integer", "must be a non-negative integer")

    if "age_bracket" in evidence and evidence["age_bracket"] not in (
        "general", "senior", "super_senior"
    ):
        add("age_bracket", "invalid_enum", "must be general, senior or super_senior")

    if "regime_chosen" in evidence and evidence["regime_chosen"] not in (
        "old_regime", "new_regime"
    ):
        add("regime_chosen", "invalid_enum", "must be old_regime or new_regime")

    for flag in ("evidence_integrity_checks_passed", "income_classification_complete"):
        if flag in evidence and not isinstance(evidence[flag], bool):
            add(flag, "invalid_boolean", "must be a boolean")

    for field in ("case_id", "taxpayer_name", "income_type", "city_type", "parent_age_bracket"):
        if field in evidence and evidence[field] is not None and not isinstance(evidence[field], str):
            add(field, "invalid_string", "must be a string")

    if "return_filed_date" in evidence and not _valid_date(evidence["return_filed_date"]):
        add("return_filed_date", "invalid_date", "must be a real date in YYYY-MM-DD format")
    if "due_date" in evidence and not _valid_date(evidence["due_date"]):
        add("due_date", "invalid_date", "must be a real date in YYYY-MM-DD format")

    if "classified_income" in evidence:
        classified = evidence["classified_income"]
        if not isinstance(classified, dict):
            add("classified_income", "type_error", "must be an object")
        else:
            for head, items in classified.items():
                if head not in _INCOME_HEADS:
                    add(f"classified_income.{head}", "unknown_field", "unknown income head")
                    continue
                if not isinstance(items, list):
                    add(f"classified_income.{head}", "type_error", "must be a list")
                    continue
                for index, item in enumerate(items):
                    base = f"classified_income.{head}[{index}]"
                    if not isinstance(item, dict):
                        add(base, "type_error", "must be an object")
                        continue
                    for item_key, value in item.items():
                        path = f"{base}.{item_key}"
                        if item_key not in _INCOME_ITEM_FIELDS:
                            add(path, "unknown_field", "unknown income-item field")
                        elif item_key in _AMOUNT_FIELDS:
                            if not _finite_number(value):
                                add(path, "invalid_number", "must be a finite number")
                            elif value < 0 and head != "head_2_house_property":
                                add(path, "negative_amount", "must not be negative for this income head")
                        elif item_key == "transaction_date":
                            if value and not _valid_date(value):
                                add(path, "invalid_date", "must be a real date in YYYY-MM-DD format")
                        elif value is not None and not isinstance(value, str):
                            add(path, "invalid_string", "must be a string")

    if "tds_credits_from_26AS" in evidence:
        credits = evidence["tds_credits_from_26AS"]
        if not isinstance(credits, list):
            add("tds_credits_from_26AS", "type_error", "must be a list")
        else:
            for index, credit in enumerate(credits):
                base = f"tds_credits_from_26AS[{index}]"
                if not isinstance(credit, dict):
                    add(base, "type_error", "must be an object")
                    continue
                for key, value in credit.items():
                    path = f"{base}.{key}"
                    if key not in _TDS_FIELDS:
                        add(path, "unknown_field", "unknown TDS-credit field")
                    elif key == "amount":
                        if not _finite_number(value):
                            add(path, "invalid_number", "must be a finite number")
                        elif value < 0:
                            add(path, "negative_amount", "must not be negative")
                    elif value is not None and not isinstance(value, str):
                        add(path, "invalid_string", "must be a string")

    return issues


def assert_valid_evidence(evidence: Any) -> None:
    """Raise EvidenceValidationError unless evidence satisfies this contract."""
    issues = validate_evidence(evidence)
    if issues:
        raise EvidenceValidationError(issues)
