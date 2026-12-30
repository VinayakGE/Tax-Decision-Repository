import pytest

from engine.locator import SourceLocator


def test_structured_path_locator():
    locator = SourceLocator(kind="structured_path", value="part_i.rows[R001].tax_deducted")
    assert locator.to_record()["value"] == "part_i.rows[R001].tax_deducted"
    assert locator.stability == "stable"


def test_pdf_page_locator_is_one_based():
    assert SourceLocator(kind="pdf_page", page_number=1).page_number == 1
    with pytest.raises(ValueError):
        SourceLocator(kind="pdf_page", page_number=0)


def test_table_row_locator_preserves_source_row_identity():
    locator = SourceLocator(kind="table_row", page_number=3, table_id="part-i", row_id="R028")
    assert locator.row_id == "R028"
    assert locator.to_record()["page_number"] == 3


def test_positional_row_must_be_marked_positional():
    locator = SourceLocator(
        kind="positional_row", page_number=4, table_id="part-i",
        row_position=2, stability="positional",
    )
    assert locator.stability == "positional"
    with pytest.raises(ValueError):
        SourceLocator(kind="positional_row", page_number=4, table_id="part-i", row_position=2)


@pytest.mark.parametrize("kwargs", [
    {"kind": "unknown"},
    {"kind": "structured_path"},
    {"kind": "table_row", "table_id": "part-i"},
    {"kind": "positional_row", "page_number": 1, "table_id": "part-i", "row_position": 0, "stability": "positional"},
    {"kind": "pdf_page", "page_number": True},
])
def test_invalid_locator_shapes_are_rejected(kwargs):
    with pytest.raises(ValueError):
        SourceLocator(**kwargs)


def test_human_review_locator_requires_description():
    with pytest.raises(ValueError):
        SourceLocator(kind="human_review")
    assert SourceLocator(kind="human_review", value="visual check required").value == "visual check required"


def test_locator_is_distinct_from_observation_identity():
    locator = SourceLocator(kind="table_row", table_id="part-i", row_id="R001")
    assert not hasattr(locator, "observation_id")
