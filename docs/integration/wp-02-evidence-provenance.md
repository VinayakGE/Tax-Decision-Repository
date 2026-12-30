# WP-02 — Evidence Provenance & Reconciliation

## WP-02.0 — Evidence Ledger contract

**Status:** contract baseline. **Scope:** source observations and provenance only. This work package does not determine tax-law eligibility, rank document authority, reconcile values, or change tax calculations.

### Core distinction

- **Observation:** a value extracted from a named source document.
- **Normalized evidence:** the current engine-facing representation.
- **Reconciliation result:** a later, explicit comparison among observations.
- **Validated tax input:** a decision-ready value supported by an approved reconciliation policy.

An observation is not proof that a value is correct, complete, legally eligible, or accepted by CPC.

### Observation contract

| Field | Meaning |
|---|---|
| observation_id | Deterministic ID derived from canonical observation content |
| source_document_id | Stable caller-supplied identifier for the source document |
| source_type | Form 16, AIS, Form 26AS, or another declared source type |
| field_path | Field path within the extracted document |
| value | Original extracted JSON value |
| extraction_method | Direct JSON, OCR, manual, etc. |
| confidence | Optional extraction confidence from 0 through 1 |
| locator | Optional page, section, row, or source location |

The source document identifier must be stable within the case. The implementation does not hash or retain original document bytes; callers must maintain the document-to-ID mapping separately.

### Invariants

1. Observations are append-only within a ledger instance.
2. Existing observations are never overwritten during normalization.
3. Values must be finite JSON data.
4. IDs are deterministic for identical observation content.
5. Identical observations are rejected as duplicates.
6. Confidence is extraction metadata, not truth probability.
7. No observation is automatically promoted to validated evidence.
8. Ledger metadata remains separate from the taxpayer evidence dictionary.

### Reconciliation statuses reserved for WP-02.2+

- MATCH
- MISMATCH
- MISSING_SOURCE
- DUPLICATE
- UNRESOLVED

No reconciliation status is emitted by WP-02.0/02.1.

### Deliberate non-goals

OCR/PDF ingestion, source precedence, automatic conflict resolution, AIS/Form 26AS equivalence assumptions, changes to tax rules, or claims of cryptographic document authenticity.

## WP-02.1 — Initial implementation

Implemented in `engine/evidence.py`:

- `EvidenceObservation`: immutable observation record with canonical JSON storage and deterministic SHA-256-derived identifier.
- `EvidenceLedger`: append-only in-memory collection with duplicate-ID rejection, field lookup, and serializable records.
- Defensive value access: nested values are decoded afresh, preventing callers from mutating stored observation state.

This is an in-memory foundation, not persistent storage or end-to-end parser integration. Parser traces remain separate until a later integration change defines stable document IDs and source-to-field mappings.
