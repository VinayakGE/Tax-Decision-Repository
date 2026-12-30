# WP-02.8 — Backward-Compatible Typed Locator Integration

**Status:** implementation candidate; requires full regression tests before merge.

## Objective

Attach typed source-location metadata to evidence observations while preserving legacy string locators and deterministic observation identities.

## Contract

- `locator` remains the legacy optional string and remains part of the existing observation identity calculation.
- `typed_locator` is an optional `SourceLocator` sidecar. It is serialized independently and does not alter `observation_id`.
- Existing records without `typed_locator` remain readable through `EvidenceObservation.from_record`.
- Typed locator records are reconstructed through the validated `SourceLocator` constructor.
- Form 26AS Part I observations receive a stable table-row locator using the source row ID. No page number or visual position is invented.
- The original legacy locator string remains present for consumers that have not migrated.

## Explicit limitations

This does not add source PDF page coordinates, bounding boxes, extraction-run identity, document hashes, authenticity verification, persistence, or full PDF extraction. The typed row locator is stable relative to the structured source row ID, not proof that the source PDF is authentic or that extraction is correct.

## Regression gates

- Existing observation IDs remain unchanged when a typed locator is added.
- Legacy records without typed locator round-trip.
- Typed locator records round-trip with all fields preserved.
- Form 26AS parser emits typed row locators.
- Full test suite passes without modifying private taxpayer documents or derived data.
