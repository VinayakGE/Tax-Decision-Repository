"""Loss-aware parser for structured Form 26AS Part I JSON.

This parser records source observations only. It does not aggregate, reconcile,
or populate the legacy tax-execution evidence shape.
"""
import json
from decimal import Decimal, InvalidOperation
from typing import Any

from engine.evidence import EvidenceObservation
from engine.locator import SourceLocator
from engine.parsers import BaseParser, EvidenceObject, ParseTrace


_ROW_FIELDS = (
    "deductor_name",
    "deductor_tan",
    "section",
    "transaction_date",
    "status_of_booking",
    "date_of_booking",
    "remarks_code",
    "amount_paid_credited",
    "tax_deducted",
    "tds_deposited",
)


class Form26ASParser(BaseParser):
    @property
    def source_type(self) -> str:
        return "form26as"

    def parse(self, document: Any) -> EvidenceObject:
        warnings = []
        if isinstance(document, str):
            try:
                data = json.loads(document)
            except json.JSONDecodeError as exc:
                data = {}
                warnings.append(f"Form 26AS JSON parse error: {exc}")
        elif isinstance(document, dict):
            data = document
        else:
            data = {}
            warnings.append(f"Form26ASParser: unexpected input type {type(document)}")

        if not isinstance(data, dict):
            warnings.append("Form 26AS JSON root must be an object; no observations emitted")
            data = {}

        document_id = data.get("source_document_id")
        if not isinstance(document_id, str) or not document_id.strip():
            warnings.append("Missing or invalid source_document_id; no observations emitted")
            rows = []
        else:
            rows = data.get("part_i", {}).get("rows", []) if isinstance(data.get("part_i"), dict) else None
            if not isinstance(rows, list):
                warnings.append("part_i.rows must be a list; no row observations emitted")
                rows = []

        observations = []
        missing_fields = []
        seen_row_ids = set()
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                warnings.append(f"Part I row {index}: expected object; row skipped")
                continue
            row_id = row.get("row_id")
            if not isinstance(row_id, str) or not row_id.strip():
                warnings.append(f"Part I row {index}: missing stable row_id; row skipped")
                continue
            if row_id in seen_row_ids:
                warnings.append(f"Part I row {index}: duplicate row_id {row_id!r}; row skipped")
                continue
            seen_row_ids.add(row_id)

            unknown_fields = sorted(set(row) - {"row_id", *_ROW_FIELDS})
            if unknown_fields:
                warnings.append(
                    f"Part I row {row_id}: unrecognized fields preserved only in source input "
                    f"and not emitted as observations: {', '.join(unknown_fields)}"
                )

            for field_name in _ROW_FIELDS:
                if field_name not in row:
                    missing_fields.append(
                        f"part_i.rows[{row_id}].{field_name}"
                    )
                    continue
                value = row[field_name]
                # Preserve source value exactly; decimal amounts should arrive as strings.
                if field_name in {"amount_paid_credited", "tax_deducted", "tds_deposited"}:
                    if isinstance(value, bool) or not isinstance(value, (str, int)):
                        warnings.append(f"Part I row {row_id}: invalid {field_name}; field skipped")
                        continue
                    try:
                        parsed_amount = Decimal(str(value))
                        if not parsed_amount.is_finite():
                            raise InvalidOperation
                    except (InvalidOperation, ValueError):
                        warnings.append(
                            f"Part I row {row_id}: malformed decimal {field_name}; field skipped"
                        )
                        continue
                try:
                    observation = EvidenceObservation.create(
                        source_document_id=document_id,
                        source_type=self.source_type,
                        field_path=f"part_i.rows[{row_id}].{field_name}",
                        value=value,
                        extraction_method="direct_json",
                        locator=f"Part I row {row_id}",
                        typed_locator=SourceLocator(
                            kind="table_row", table_id="form26as-part-i", row_id=row_id
                        ),
                    )
                except (TypeError, ValueError) as exc:
                    warnings.append(
                        f"Part I row {row_id}: invalid {field_name}; field skipped ({exc})"
                    )
                    continue
                observations.append(observation)

        evidence = {
            "source_document_id": document_id if isinstance(document_id, str) else None,
            "source_type": self.source_type,
            "assessment_year": data.get("assessment_year"),
            "observations": [item.to_record() if hasattr(item, "to_record") else {
                "observation_id": item.observation_id,
                "source_document_id": item.source_document_id,
                "source_type": item.source_type,
                "field_path": item.field_path,
                "value": item.value,
                "extraction_method": item.extraction_method,
                "confidence": item.confidence,
                "locator": item.locator,
                "typed_locator": item.typed_locator.to_record() if item.typed_locator else None,
            } for item in observations],
        }
        fields_extracted = ["observations"] if observations else []
        trace = ParseTrace(
            source_file="<form26as_json>",
            extraction_method="direct_json",
            fields_extracted=fields_extracted,
            fields_missing=missing_fields,
            field_confidence={name: 1.0 for name in fields_extracted},
            warnings=warnings,
        )
        return EvidenceObject(evidence=evidence, trace=trace, source_type=self.source_type)
