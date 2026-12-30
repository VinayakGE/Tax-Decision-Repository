"""Typed, loss-aware source locators.

A locator describes where extracted content was found. It is not an
observation ID and does not prove that the source document is authentic.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class SourceLocator:
    """A typed pointer to source content with explicit positional stability."""

    kind: str
    value: Optional[str] = None
    page_number: Optional[int] = None
    table_id: Optional[str] = None
    row_id: Optional[str] = None
    row_position: Optional[int] = None
    stability: str = "stable"

    KINDS = frozenset({
        "structured_path", "pdf_page", "table_row", "positional_row", "human_review"
    })
    STABILITIES = frozenset({"stable", "positional"})

    def __post_init__(self) -> None:
        if self.kind not in self.KINDS:
            raise ValueError("unsupported locator kind")
        if self.stability not in self.STABILITIES:
            raise ValueError("stability must be stable or positional")
        if self.value is not None and (not isinstance(self.value, str) or not self.value.strip()):
            raise ValueError("value must be a non-empty string or None")
        for name in ("table_id", "row_id"):
            item = getattr(self, name)
            if item is not None and (not isinstance(item, str) or not item.strip()):
                raise ValueError(f"{name} must be a non-empty string or None")
        for name in ("page_number", "row_position"):
            item = getattr(self, name)
            if item is not None and (
                isinstance(item, bool) or not isinstance(item, int) or item < 1
            ):
                raise ValueError(f"{name} must be a positive integer or None")

        if self.kind == "structured_path" and self.value is None:
            raise ValueError("structured_path requires value")
        if self.kind == "pdf_page" and self.page_number is None:
            raise ValueError("pdf_page requires a 1-based page_number")
        if self.kind == "table_row" and (self.table_id is None or self.row_id is None):
            raise ValueError("table_row requires table_id and row_id")
        if self.kind == "positional_row":
            if self.page_number is None or self.table_id is None or self.row_position is None:
                raise ValueError("positional_row requires page_number, table_id, and row_position")
            if self.stability != "positional":
                raise ValueError("positional_row must declare positional stability")
        if self.kind == "human_review" and self.value is None:
            raise ValueError("human_review requires a descriptive value")

    def to_record(self) -> dict:
        """Return a JSON-compatible record without inventing unavailable fields."""
        return {
            "kind": self.kind,
            "value": self.value,
            "page_number": self.page_number,
            "table_id": self.table_id,
            "row_id": self.row_id,
            "row_position": self.row_position,
            "stability": self.stability,
        }
