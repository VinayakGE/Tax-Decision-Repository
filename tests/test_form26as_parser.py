import json
from pathlib import Path

from engine.parsers.form26as import Form26ASParser


FIXTURE = Path(__file__).parent / "fixtures" / "form26as_synthetic.json"


def load_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_parser_preserves_every_populated_row_field_in_source_order():
    data = load_fixture()
    result = Form26ASParser().parse(data)
    observations = result.evidence["observations"]
    expected = sum(1 for row in data["part_i"]["rows"] for key in row if key != "row_id")
    assert len(observations) == expected
    assert observations[0]["field_path"] == "part_i.rows[R001].deductor_name"
    assert observations[-1]["field_path"] == "part_i.rows[R005].tds_deposited"


def test_negative_reprocessing_values_and_codes_are_preserved():
    result = Form26ASParser().parse(load_fixture())
    values = {x["field_path"]: x["value"] for x in result.evidence["observations"]}
    assert values["part_i.rows[R003].remarks_code"] == "G"
    assert values["part_i.rows[R003].status_of_booking"] == "F"
    assert values["part_i.rows[R003].tds_deposited"] == "-975.42"


def test_equal_amounts_with_distinct_row_ids_remain_distinct():
    result = Form26ASParser().parse(load_fixture())
    records = [x for x in result.evidence["observations"]
               if x["field_path"].endswith(".tds_deposited")
               and x["value"] == "42750.63"]
    assert len(records) == 3
    assert len({x["observation_id"] for x in records}) == 3


def test_decimal_values_are_preserved_as_strings():
    result = Form26ASParser().parse(load_fixture())
    item = next(x for x in result.evidence["observations"]
                if x["field_path"] == "part_i.rows[R001].tds_deposited")
    assert item["value"] == "42750.63"
    assert isinstance(item["value"], str)


def test_missing_optional_fields_remain_missing():
    result = Form26ASParser().parse(load_fixture())
    paths = {x["field_path"] for x in result.evidence["observations"]}
    assert "part_i.rows[R004].transaction_date" not in paths
    assert "part_i.rows[R004].remarks_code" not in paths


def test_repeated_parse_produces_deterministic_observation_ids():
    data = load_fixture()
    first = Form26ASParser().parse(data).evidence["observations"]
    second = Form26ASParser().parse(data).evidence["observations"]
    assert [x["observation_id"] for x in first] == [x["observation_id"] for x in second]


def test_changing_a_source_value_changes_its_observation_identity():
    data = load_fixture()
    first = Form26ASParser().parse(data).evidence["observations"]
    data["part_i"]["rows"][0]["tds_deposited"] = "42750.64"
    second = Form26ASParser().parse(data).evidence["observations"]
    old = next(x for x in first if x["field_path"].endswith(".tds_deposited"))
    new = next(x for x in second if x["field_path"].endswith(".tds_deposited"))
    assert old["observation_id"] != new["observation_id"]


def test_parser_does_not_mutate_source_input():
    data = load_fixture()
    before = json.dumps(data, sort_keys=True)
    Form26ASParser().parse(data)
    assert json.dumps(data, sort_keys=True) == before


def test_malformed_rows_are_reported_not_silently_ignored():
    data = load_fixture()
    data["part_i"]["rows"].append({"deductor_name": "No stable identity"})
    result = Form26ASParser().parse(data)
    assert any("missing stable row_id" in warning for warning in result.trace.warnings)


def test_parser_keeps_form26as_source_type_distinct():
    result = Form26ASParser().parse(load_fixture())
    assert result.source_type == "form26as"
    assert all(x["source_type"] == "form26as" for x in result.evidence["observations"])


def test_float_amount_is_rejected_with_trace_warning():
    data = load_fixture()
    data["part_i"]["rows"][0]["tds_deposited"] = 42750.63
    result = Form26ASParser().parse(data)
    paths = {x["field_path"] for x in result.evidence["observations"]}
    assert "part_i.rows[R001].tds_deposited" not in paths
    assert any("invalid tds_deposited" in warning for warning in result.trace.warnings)


def test_non_object_json_root_is_reported_without_crashing():
    result = Form26ASParser().parse("[]")
    assert result.evidence["observations"] == []
    assert any("root must be an object" in warning for warning in result.trace.warnings)


def test_malformed_decimal_string_is_rejected_with_warning():
    data = load_fixture()
    data["part_i"]["rows"][0]["tds_deposited"] = "not-a-number"
    result = Form26ASParser().parse(data)
    paths = {x["field_path"] for x in result.evidence["observations"]}
    assert "part_i.rows[R001].tds_deposited" not in paths
    assert any("malformed decimal tds_deposited" in warning for warning in result.trace.warnings)


def test_unknown_fields_are_reported_not_silently_ignored():
    data = load_fixture()
    data["part_i"]["rows"][0]["unmapped_field"] = "source-value"
    result = Form26ASParser().parse(data)
    assert any("unrecognized fields" in warning and "unmapped_field" in warning
               for warning in result.trace.warnings)


def test_missing_fields_are_recorded_in_parse_trace():
    data = load_fixture()
    data["part_i"]["rows"][0].pop("tax_deducted")

    result = Form26ASParser().parse(data)

    assert "part_i.rows[R001].tax_deducted" in result.trace.fields_missing


def test_multiple_missing_fields_are_recorded_without_warnings():
    data = load_fixture()
    data["part_i"]["rows"][0].pop("tax_deducted")
    data["part_i"]["rows"][1].pop("remarks_code")

    result = Form26ASParser().parse(data)

    assert "part_i.rows[R001].tax_deducted" in result.trace.fields_missing
    assert "part_i.rows[R002].remarks_code" in result.trace.fields_missing
    assert result.trace.warnings == []



def test_form26as_observations_include_typed_source_row_locator():
    result = Form26ASParser().parse(load_fixture())
    item = next(
        x for x in result.evidence["observations"]
        if x["field_path"] == "part_i.rows[R001].tds_deposited"
    )
    assert item["locator"] == "Part I row R001"
    assert item["typed_locator"] == {
        "kind": "table_row",
        "value": None,
        "page_number": None,
        "table_id": "form26as-part-i",
        "row_id": "R001",
        "row_position": None,
        "stability": "stable",
    }


def test_typed_locator_survives_parser_ledger_serialization_and_reconstruction():
    from engine.evidence import EvidenceLedger, EvidenceObservation

    parsed = Form26ASParser().parse(load_fixture())
    ledger = EvidenceLedger(
        EvidenceObservation.from_record(item)
        for item in parsed.evidence["observations"]
    )

    serialized = ledger.to_records()
    reconstructed = EvidenceLedger(
        EvidenceObservation.from_record(item) for item in serialized
    )

    assert len(reconstructed.observations) == len(parsed.evidence["observations"])
    assert [
        item.observation_id for item in reconstructed.observations
    ] == [item["observation_id"] for item in parsed.evidence["observations"]]
    # Compare every typed locator field, not only table identity.
    assert [
        item.typed_locator.to_record() if item.typed_locator else None
        for item in reconstructed.observations
    ] == [item["typed_locator"] for item in serialized]
    assert [item.locator for item in reconstructed.observations] == [
        item["locator"] for item in serialized
    ]
