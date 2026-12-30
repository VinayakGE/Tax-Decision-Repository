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



def test_direct_constructor_rejects_invalid_confidence():
    item = make_observation()
    with pytest.raises(ValueError, match="confidence"):
        EvidenceObservation(
            observation_id=item.observation_id,
            source_document_id=item.source_document_id,
            source_type=item.source_type,
            field_path=item.field_path,
            value_json=item.value_json,
            extraction_method=item.extraction_method,
            confidence=2.0,
            locator=item.locator,
        )


def test_direct_constructor_rejects_forged_identity():
    item = make_observation()
    with pytest.raises(ValueError, match="does not match"):
        EvidenceObservation(
            observation_id="EVO-forged",
            source_document_id=item.source_document_id,
            source_type=item.source_type,
            field_path=item.field_path,
            value_json=item.value_json,
            extraction_method=item.extraction_method,
            confidence=item.confidence,
            locator=item.locator,
        )


def test_direct_constructor_rejects_noncanonical_value_json():
    item = make_observation()
    with pytest.raises(ValueError, match="canonical"):
        EvidenceObservation(
            observation_id=item.observation_id,
            source_document_id=item.source_document_id,
            source_type=item.source_type,
            field_path=item.field_path,
            value_json='{"b": 2, "a": 1}',
            extraction_method=item.extraction_method,
            confidence=item.confidence,
            locator=item.locator,
        )



def test_typed_locator_round_trips_without_changing_observation_id():
    from engine.locator import SourceLocator

    legacy = make_observation()
    typed = EvidenceObservation.create(
        source_document_id="DOC-F16-001",
        source_type="form16_json",
        field_path="tds.amount",
        value=45000,
        extraction_method="direct_json",
        confidence=1.0,
        locator="Part A / row 1",
        typed_locator=SourceLocator(
            kind="table_row", table_id="form16-part-a", row_id="row-1"
        ),
    )
    assert typed.observation_id == legacy.observation_id
    record = EvidenceLedger([typed]).to_records()[0]
    restored = EvidenceObservation.from_record(record)
    assert restored.observation_id == typed.observation_id
    assert restored.typed_locator == typed.typed_locator
    assert restored.locator == "Part A / row 1"


def test_legacy_record_without_typed_locator_still_round_trips():
    item = make_observation()
    record = EvidenceLedger([item]).to_records()[0]
    record.pop("typed_locator")
    restored = EvidenceObservation.from_record(record)
    assert restored.observation_id == item.observation_id
    assert restored.typed_locator is None


def test_typed_locator_does_not_affect_observation_identity():
    from engine.locator import SourceLocator

    common = dict(
        source_document_id="DOC-F16-001",
        source_type="form16_json",
        field_path="tds.amount",
        value=45000,
        extraction_method="direct_json",
        locator="Part A / row 1",
    )
    first = EvidenceObservation.create(
        **common,
        typed_locator=SourceLocator(kind="pdf_page", page_number=2),
    )
    second = EvidenceObservation.create(
        **common,
        typed_locator=SourceLocator(kind="pdf_page", page_number=3),
    )
    assert first.observation_id == second.observation_id
