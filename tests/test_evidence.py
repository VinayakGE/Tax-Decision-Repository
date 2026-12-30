import pytest
from engine.evidence import EvidenceLedger, EvidenceObservation


def make_observation(**overrides):
    data = dict(source_document_id="DOC-F16-001", source_type="form16_json",
                field_path="tds.amount", value=45000,
                extraction_method="direct_json", confidence=1.0,
                locator="Part A / row 1")
    data.update(overrides)
    return EvidenceObservation.create(**data)


def test_identity_is_deterministic():
    assert make_observation().observation_id == make_observation().observation_id


def test_source_documents_have_distinct_ids():
    assert make_observation().observation_id != make_observation(source_document_id="DOC-AIS-001").observation_id


def test_value_is_defensive_copy():
    item = make_observation(value={"nested": {"page": 1}})
    value = item.value
    value["nested"]["page"] = 9
    assert item.value["nested"]["page"] == 1


def test_rejects_non_json_or_non_finite_values():
    with pytest.raises(ValueError):
        make_observation(value=float("nan"))
    with pytest.raises(ValueError):
        make_observation(value=object())


@pytest.mark.parametrize("confidence", [-0.1, 1.1, True, "high"])
def test_rejects_invalid_confidence(confidence):
    with pytest.raises(ValueError):
        make_observation(confidence=confidence)


def test_ledger_rejects_duplicate_observation():
    item = make_observation()
    ledger = EvidenceLedger([item])
    with pytest.raises(ValueError, match="duplicate observation"):
        ledger.append(item)
    assert len(ledger.observations) == 1


def test_field_lookup_and_serialization():
    ledger = EvidenceLedger([make_observation(), make_observation(field_path="salary.gross", value=900000)])
    assert len(ledger.for_field("tds.amount")) == 1
    assert ledger.to_records()[0]["value"] == 45000


def test_ledger_rejects_untyped_input():
    with pytest.raises(TypeError):
        EvidenceLedger().append({"value": 1})
