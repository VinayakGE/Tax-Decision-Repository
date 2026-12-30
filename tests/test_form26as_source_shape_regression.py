"""Source-shaped synthetic regression coverage for Form 26AS Part I.

The generated records are wholly synthetic. They reproduce structural patterns
observed during private PDF validation without copying taxpayer data.
"""
from engine.parsers.form26as import Form26ASParser


def build_source_shaped_document():
    rows = []

    for index in range(1, 13):
        rows.append({
            "row_id": f"EMP{index:03d}",
            "deductor_name": "Synthetic Employer",
            "deductor_tan": "SYNTHETAN01",
            "section": "192",
            "transaction_date": f"2024-{(index - 1) // 3 + 4:02d}-28",
            "status_of_booking": "F",
            "date_of_booking": "2024-11-15",
            "remarks_code": "",
            "amount_paid_credited": f"{100000 + index * 1250}.00",
            "tax_deducted": f"{10000 + index * 125}.00",
            "tds_deposited": f"{10000 + index * 125}.00",
        })

    for index in range(1, 396):
        reversal = index <= 172
        amount = f"{500 + index}.25"
        tax = f"{(500 + index) * 0.02:.2f}"
        if reversal:
            amount = f"-{amount}"
            tax = f"-{tax}"
        rows.append({
            "row_id": f"VDA{index:03d}",
            "deductor_name": "Synthetic VDA Platform",
            "deductor_tan": "SYNTHETAN02",
            "section": "194S",
            "transaction_date": "2024-06-25",
            "status_of_booking": "F",
            "date_of_booking": "2024-08-09",
            "remarks_code": "G" if reversal else "",
            "amount_paid_credited": amount,
            "tax_deducted": tax,
            "tds_deposited": tax,
        })

    return {
        "source_document_id": "SYNTH-FORM26AS-SOURCE-SHAPE-001",
        "assessment_year": "AY2025-26",
        "part_i": {"rows": rows},
    }


def test_source_shaped_document_preserves_407_rows_and_all_observations():
    data = build_source_shaped_document()
    result = Form26ASParser().parse(data)

    assert len(data["part_i"]["rows"]) == 407
    assert len(result.evidence["observations"]) == 407 * 10
    assert result.trace.warnings == []
    assert result.trace.fields_missing == []


def test_source_shaped_document_preserves_section_distribution():
    rows = build_source_shaped_document()["part_i"]["rows"]

    assert sum(row["section"] == "192" for row in rows) == 12
    assert sum(row["section"] == "194S" for row in rows) == 395
    assert {row["status_of_booking"] for row in rows} == {"F"}


def test_source_shaped_document_preserves_reversal_and_remarks_pattern():
    rows = build_source_shaped_document()["part_i"]["rows"]
    reversals = [row for row in rows if row["amount_paid_credited"].startswith("-")]
    g_remarks = [row for row in rows if row["remarks_code"] == "G"]

    assert len(reversals) == 172
    assert len(g_remarks) == 172
    assert all(row["section"] == "194S" for row in reversals)
    assert all(row["tax_deducted"].startswith("-") for row in reversals)
    assert all(row["tds_deposited"].startswith("-") for row in reversals)


def test_source_shaped_observations_keep_each_row_identity_distinct():
    result = Form26ASParser().parse(build_source_shaped_document())
    row_paths = {
        item["field_path"].split("].", 1)[0]
        for item in result.evidence["observations"]
    }

    assert len(row_paths) == 407
