import json
from pathlib import Path

from engine.parsers.form26as import Form26ASParser


FIXTURE = Path(__file__).parent / "fixtures" / "form26as_regression_synthetic.json"


def load_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_regression_fixture_preserves_all_rows_and_populated_fields():
    data = load_fixture()
    result = Form26ASParser().parse(data)

    expected = sum(
        1 for row in data["part_i"]["rows"]
        for field in row if field != "row_id"
    )
    assert len(result.evidence["observations"]) == expected
    assert result.trace.warnings == []
    assert len(data["part_i"]["rows"]) == 8


def test_regression_fixture_covers_booking_statuses_and_sections():
    rows = load_fixture()["part_i"]["rows"]
    assert {row["status_of_booking"] for row in rows} == {"F", "P", "M", "U", "O", "Z"}
    assert {row["section"] for row in rows} == {"192", "194S"}


def test_regression_fixture_preserves_reversal_and_g_remark():
    result = Form26ASParser().parse(load_fixture())
    values = {item["field_path"]: item["value"] for item in result.evidence["observations"]}

    assert values["part_i.rows[S003].remarks_code"] == "G"
    assert values["part_i.rows[S003].amount_paid_credited"] == "-58321.40"
    assert values["part_i.rows[S003].tax_deducted"] == "-1166.43"
    assert values["part_i.rows[S003].tds_deposited"] == "-1166.43"


def test_equal_values_with_distinct_rows_are_not_collapsed():
    result = Form26ASParser().parse(load_fixture())
    items = [
        item for item in result.evidence["observations"]
        if item["field_path"].endswith(".tds_deposited")
        and item["value"] == "18450.25"
    ]

    assert len(items) == 2
    assert len({item["observation_id"] for item in items}) == 2


def test_missing_optional_field_is_reported_without_fabricating_value():
    result = Form26ASParser().parse(load_fixture())
    paths = {item["field_path"] for item in result.evidence["observations"]}

    assert "part_i.rows[S008].remarks_code" not in paths
    assert "part_i.rows[S008].remarks_code" in result.trace.fields_missing


def test_regression_fixture_observation_ids_are_deterministic():
    data = load_fixture()
    first = Form26ASParser().parse(data).evidence["observations"]
    second = Form26ASParser().parse(data).evidence["observations"]

    assert [item["observation_id"] for item in first] == [
        item["observation_id"] for item in second
    ]
