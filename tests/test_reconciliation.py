import pytest

from engine.evidence import EvidenceObservation
from engine.reconciliation import ReconciliationKey, reconcile_observations


def obs(source, value, *, doc=None, field="tds.amount", locator="row-1"):
    return EvidenceObservation.create(
        source_document_id=doc or f"DOC-{source}",
        source_type=source,
        field_path=field,
        value=value,
        extraction_method="direct_json",
        locator=locator,
    )


def key(**overrides):
    values = dict(
        taxpayer_scope="CASE-001",
        tax_period="FY2024-25",
        concept="salary_tds_deducted",
        amount_basis="tds_amount",
        currency="INR",
        identity_dimensions=(("section", "192"), ("tan", "TAN-001")),
    )
    values.update(overrides)
    return ReconciliationKey(**values)


def run(items, tolerance=0):
    return reconcile_observations(
        items, key(),
        required_source_types=("form16_json", "form26as_json"),
        tolerance=tolerance,
    )


def test_equal_aligned_amounts_match():
    result = run([obs("form16_json", 45000), obs("form26as_json", 45000)])
    assert result.status == "MATCH"
    assert result.reason_code == "amounts_within_tolerance"


def test_amounts_outside_explicit_tolerance_mismatch():
    result = run([obs("form16_json", 45000), obs("form26as_json", 45002)], tolerance=1)
    assert result.status == "MISMATCH"


def test_missing_required_source_is_reported():
    result = run([obs("form16_json", 45000)])
    assert result.status == "MISSING_SOURCE"
    assert "form26as_json" in result.explanation


def test_only_one_source_type_is_unresolved():
    result = reconcile_observations(
        [obs("form16_json", 45000, doc="A"), obs("form16_json", 45000, doc="B", locator="row-2")],
        key(), required_source_types=("form16_json",), tolerance=0,
    )
    assert result.status == "UNRESOLVED"


def test_repeated_source_document_field_identity_is_duplicate():
    result = run([
        obs("form16_json", 45000, doc="SAME"),
        obs("form16_json", 45000, doc="SAME"),
        obs("form26as_json", 45000),
    ])
    assert result.status == "DUPLICATE"


def test_distinct_transaction_locators_are_not_duplicates_but_need_row_policy():
    result = reconcile_observations(
        [
            obs("ais_json", 100, doc="AIS-1", locator="transaction-1"),
            obs("ais_json", 100, doc="AIS-1", locator="transaction-2"),
            obs("form26as_json", 100),
        ],
        key(concept="interest_tds", amount_basis="tds_amount"),
        required_source_types=("ais_json", "form26as_json"),
    )
    assert result.status == "UNRESOLVED"
    assert result.reason_code == "multiple_observations_per_source_need_policy"
    assert result.observation_ids


def test_tds_and_income_concepts_are_not_implicitly_compared():
    tds_key = key(concept="tds_amount", amount_basis="tax_deducted")
    income_key = key(concept="gross_income", amount_basis="gross_income")
    assert tds_key != income_key


def test_observations_are_not_mutated():
    items = [obs("form16_json", 45000), obs("form26as_json", 45000)]
    before = [(o.observation_id, o.value_json) for o in items]
    run(items)
    assert [(o.observation_id, o.value_json) for o in items] == before


def test_result_identity_is_independent_of_input_order():
    a, b = obs("form16_json", 45000), obs("form26as_json", 45000)
    assert run([a, b]).reconciliation_id == run([b, a]).reconciliation_id


def test_negative_tolerance_rejected():
    with pytest.raises(ValueError, match="tolerance"):
        run([obs("form16_json", 45000), obs("form26as_json", 45000)], tolerance=-1)


def test_boolean_amount_is_unresolved_not_numeric_one():
    result = run([obs("form16_json", True), obs("form26as_json", 1)])
    assert result.status == "UNRESOLVED"


def test_key_requires_explicit_non_empty_semantics():
    with pytest.raises(ValueError):
        key(amount_basis=" ")


def test_unrequested_source_type_is_unresolved():
    result = reconcile_observations(
        [
            obs("form16_json", 45000),
            obs("form26as_json", 45000),
            obs("ais_json", 45000),
        ],
        key(),
        required_source_types=("form16_json", "form26as_json"),
    )
    assert result.status == "UNRESOLVED"
    assert result.reason_code == "unexpected_source_type"
