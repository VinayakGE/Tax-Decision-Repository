# WP-02.3 — Form 26AS Observation Contract

**Status:** implementation contract; parser implementation remains isolated and pending review  
**Branch:** `feature/wp-02-3-form26as-observation-contract`  
**Baseline:** `main` after WP-02.2  
**Scope:** define a loss-aware normalized representation for Part I Form 26AS TDS rows before parser implementation. No tax computation or source precedence.

## 1. Objective

Convert a structured representation of Form 26AS Part I into source-preserving observations. The parser must preserve the statement's reported row semantics, including negative/reprocessing rows and booking status. It must not turn the statement into a single net amount by discarding rows.

This work starts with a structured JSON representation of the PDF. PDF/OCR extraction, authenticity verification, and direct PDF parsing are out of scope.

## 2. Source identity and document metadata

The input contract should carry, when available:

- document identifier supplied by the ingestion layer (not inferred from taxpayer PAN);
- statement assessment year;
- statement generation/download date, if present;
- taxpayer scope as a pseudonymous case identifier;
- source type exactly `form26as`;
- statement part and row locator.

Do not store PAN, full name, address, bank details, or unredacted source document content in repository fixtures. A test fixture must use synthetic identifiers and synthetic values. Original taxpayer documents remain outside Git.

## 3. Part I row representation

Each Part I row is preserved independently with these source fields where available:

| Field | Meaning |
|---|---|
| `deductor_name` | Name as displayed by the statement |
| `deductor_tan` | TAN as displayed |
| `section` | TDS section, e.g. 192 or 194S |
| `transaction_date` | Source transaction date |
| `status_of_booking` | Source booking status: U/M/P/F/O/Z |
| `date_of_booking` | Booking date |
| `remarks_code` | Source remarks marker, including G |
| `amount_paid_credited` | Gross amount paid/credited |
| `tax_deducted` | Tax deducted, including source-reported components |
| `tds_deposited` | TDS deposited |
| `row_number` | Source row number or stable page/table locator |

The exact input field names may follow the upstream extraction schema, but the mapping must be explicit and tested. Missing source fields remain missing; do not manufacture empty strings or zeroes unless the source explicitly reports zero.

## 4. Preservation rules

1. Preserve every source row, including negative amounts and rows marked with remarks `G`.
2. Preserve decimal precision exactly as represented by the structured input. Use decimal-safe parsing; do not convert through binary floating point.
3. Preserve status and remarks independently. A booking status of `F` means Final according to the statement legend; it is not a general guarantee of document authenticity or legal correctness.
4. Do not drop, deduplicate, net, aggregate, or reorder source rows in the parser output.
5. A negative row is not automatically a duplicate or an error. It may represent a reversal/reprocessing entry.
6. Equal positive rows are not automatically duplicates.
7. Do not infer a missing TAN, section, transaction date, or deductor identity from a name or amount.
8. Retain the original source row locator so a reviewer can trace each observation back to the statement.

## 5. Observation mapping

The parser should emit one `EvidenceObservation` per populated source field per source row, using:

- `source_type = "form26as"`;
- a stable field path, e.g. `part_i.rows[<stable-row-id>].tds_deposited`;
- a stable source document identifier;
- a row locator (page/table/row or upstream row ID);
- extraction method identifying structured JSON mapping (not OCR confidence);
- the raw source value, not a normalized or netted value.

The current parser requires a non-empty, unique `row_id` for each Part I row. Rows without a stable `row_id`, and repeated `row_id` values, are skipped with explicit trace warnings; they are not emitted as observations. A source row number or page/table locator fallback is not implemented yet. Do not use the amount alone as identity.

A typed row model may be introduced as an intermediate representation, but it must not replace the immutable observations or obscure raw values.

## 6. Reconciliation boundary

WP-02.3 does not implement aggregation or transaction-level matching.

- Form 16 salary TDS and Form 26AS section 192 TDS may be compared only after taxpayer, financial year, TAN, section, and amount basis are aligned.
- Form 26AS gross amount paid/credited is not the same concept as TDS deducted or TDS deposited.
- Form 26AS transaction rows must not be compared directly with a Form 16 employer-level total unless a documented aggregation policy defines the exact grouping and treatment of reversals.
- Part I and Part VI are different statement sections and must not be conflated.
- AIS entries must retain source type `ais_json`; they must never be relabelled as Form 26AS.
- A statement summary total, where present, is a separate source observation with its own field path and locator. It must not be synthesized by the parser.

## 7. Booking and remarks semantics

The parser records source codes; a separate interpretation layer may map them to labels.

For the supplied statement legend:
- booking status: U = Unmatched, M = Matched, P = Provisional, F = Final, O = Overbooked, Z = Mismatch;
- remarks: G = Reprocessing of Statement.

The parser must retain the original code even if it also exposes a display label. Do not treat `G` as a universal reversal flag without preserving the associated signed values and row context.

## 8. Initial synthetic fixture requirements

Create a synthetic Part I fixture containing:
- at least one section 192 row with a positive TDS value and final booking status;
- at least one section 194S positive row;
- at least one negative section 194S row with remarks G;
- two equal positive rows with distinct row identities;
- one non-final booking status;
- decimal amounts with paise;
- one row with an optional field absent.

No PAN, real name, real TAN, real deductor identity, real transaction date, or copied taxpayer amount may appear in the fixture.

## 9. Acceptance tests

Before connecting this parser to the pipeline, tests must establish:

1. Every valid row with a unique non-empty `row_id` is represented in source order; invalid rows are explicitly warned and skipped under the current implementation.
2. Negative values remain negative.
3. Remarks G and booking status are retained without collapsing the row.
4. Equal amounts with distinct row IDs remain distinct observations.
5. Decimal precision is preserved without float drift.
6. Missing optional fields remain missing.
7. Stable row locators yield deterministic observation IDs across repeated parses.
8. Changing a source value changes the corresponding observation identity.
9. The parser never labels AIS data as Form 26AS.
10. Parser output does not mutate source input.
11. No aggregate or net amount is silently produced.
12. Invalid/malformed rows produce explicit trace warnings or a validation failure; they are not silently discarded. A warning-and-skip outcome is not equivalent to complete source-row preservation.

## 10. Non-goals

- PDF/OCR extraction;
- PAN/name/address extraction or persistence;
- digital signature or authenticity verification;
- legal interpretation of TDS credit entitlement;
- source precedence or automatic conflict resolution;
- row aggregation, netting, or duplicate resolution;
- changes to tax execution inputs;
- modifications to existing AIS/Form 16 parser behavior.

## 11. Implementation sequence

1. Review the contract and its explicit invalid-row behaviour.
2. Add synthetic fixture and typed input validation.
3. Implement a pure Form 26AS structured-data parser that emits observations for valid, uniquely identified rows.
4. Add deterministic and adversarial tests.
5. Run the full test suite in Codespaces.
6. Review the diff and fixture for privacy and semantic loss before opening a draft PR.
