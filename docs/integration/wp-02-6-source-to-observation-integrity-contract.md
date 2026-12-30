# WP-02.6 — Source-to-Observation Integrity Contract

**Status:** proposed contract for review  
**Target:** evidence ingestion and provenance layer  
**Baseline:** `main` after WP-02.5  
**Scope:** define the evidence chain from an original source document to extracted observations and validation findings. This contract does not implement PDF extraction, authenticate documents, interpret tax law, or change tax execution.

## 1. Objective

Jarviz must be able to answer, for every observation:

1. Which source document and document version did it come from?
2. Where in that source was the value located?
3. Which extraction process and version produced it?
4. Was the value copied exactly, normalized, inferred, or manually corrected?
5. What validation was performed, and what remains uncertain?

The integrity chain is:

`Source document → Document identity → Page/region locator → Extracted field → EvidenceObservation → Validation result`

A break in this chain must be visible. The system must not silently convert missing provenance into a confident observation.

## 2. Terminology and trust boundaries

- **Source document:** the original user-provided file, such as a PDF, JSON, or spreadsheet.
- **Document identity:** stable case-scoped identifier plus a cryptographic digest of the exact file bytes, when the bytes are available.
- **Extraction artifact:** machine-readable output produced by a named extraction process/version.
- **Source locator:** page, table, row, bounding box, or structured path locating the source content.
- **Observation:** a single source-derived field value recorded by the evidence layer.
- **Transformation:** an explicit operation such as date parsing, whitespace cleanup, decimal parsing, or code mapping.
- **Validation finding:** a reproducible result that compares the extraction with source structure or an independent check.

An observation is not proof of document authenticity, legal entitlement, completeness, or acceptance by the tax authority.

## 3. Document identity and integrity

When original bytes are available to the ingestion layer, record:

- opaque `source_document_id` (not PAN, name, or another taxpayer identifier);
- cryptographic digest algorithm and digest, initially SHA-256;
- byte length;
- detected media type and file extension separately;
- ingestion timestamp in UTC;
- case-scoped pseudonymous reference;
- document version or replacement relationship, if known.

Rules:

1. Hash the exact original bytes before parsing or transformation.
2. Do not hash extracted text as a substitute for hashing the source file.
3. A changed byte sequence creates a different document digest, even if the visible text appears unchanged.
4. A digest establishes byte-level identity/integrity relative to a previously recorded digest; it does not establish who issued the document or whether its contents are true.
5. Do not infer issuer, authenticity, signature validity, or legal status from file name, extension, PDF metadata, or digest.
6. If original bytes are unavailable, record the limitation explicitly. Do not manufacture a digest or imply that the source file was verified.
7. Keep the document-to-case mapping and original files in an appropriately protected private storage boundary. Never put real source documents or their raw digests in public synthetic fixtures by default.

## 4. Extraction run provenance

Every extraction run should be identifiable and reproducible where practical. Record:

- extraction_run_id;
- source_document_id and source digest, if available;
- extractor name and version;
- parser/schema version;
- runtime/library versions when they can affect output;
- extraction configuration identifier;
- run timestamp;
- input and output artifact digests, where available;
- run status and structured warnings/errors.

The extraction run record must distinguish:
- successful extraction;
- partial extraction;
- failed extraction;
- unsupported document;
- manual review required.

A successful process exit is not evidence that extraction was complete or accurate.

## 5. Source locator contract

Every observation should carry the strongest available source locator without inventing precision.

Supported locator forms may include:

- structured source path (for JSON/XML);
- PDF page number (1-based);
- table identifier and row identifier;
- source row/serial number;
- bounding box or character span, if the extraction technology reliably supplies it;
- a human-readable locator for review.

Rules:

1. Preserve source row identity separately from the parser's internal observation ID.
2. Do not use amount, date, or deductor name alone as row identity.
3. If the source has no stable row ID, use a documented composite locator such as document version + page + table + row position. Mark it as positional and therefore potentially unstable under document re-pagination or layout changes.
4. If a locator cannot be established, record locator status as unavailable and lower the validation state; do not silently claim row-level traceability.
5. Page and row locators must be validated against the actual source layout for page-boundary cases, including continued tables.

## 6. Field-level extraction record

For each extracted field, retain or be able to reconstruct:

- observation_id;
- source_document_id and extraction_run_id;
- source_type;
- field_path;
- raw extracted value and JSON type;
- source locator;
- extraction method;
- optional confidence, explicitly defined as extraction confidence rather than truth probability;
- transformation history;
- validation state and applicable finding identifiers.

Transformation history must identify each operation and preserve the original extracted value. Examples include trimming layout whitespace, parsing a date, or converting a decimal string into a Decimal for computation.

Never overwrite the raw extracted value with a normalized value. Never replace an absent source value with zero, empty string, or a guessed default unless the source explicitly contains that value.

## 7. Validation states

Use explicit, non-interchangeable states. Initial recommended vocabulary:

| State | Meaning |
|---|---|
| `SOURCE_LOCATED` | A source locator is available and has been associated with the field. |
| `STRUCTURALLY_VALID` | The extracted field conforms to the expected data shape/type. |
| `SOURCE_COMPARED` | The field was compared with the corresponding source content under a documented method. |
| `INDEPENDENTLY_CORROBORATED` | A separate source or method supports the value; semantic equivalence must be established. |
| `UNVERIFIED` | One or more required checks have not been performed. |
| `AMBIGUOUS` | More than one plausible source interpretation or field mapping exists. |
| `FAILED` | A defined validation check failed. |

A state is not a single confidence score. Preserve individual findings and the method that produced each state. Do not infer `INDEPENDENTLY_CORROBORATED` from repeating the same extraction with the same library and same source text.

## 8. Completeness and loss accounting

An extraction report must account for:

- source pages inspected and pages not inspected;
- source tables detected and tables processed;
- source rows detected, emitted, skipped, and unresolved;
- recognized fields present, missing, malformed, and rejected;
- unknown source fields;
- duplicate or conflicting row identifiers;
- page-boundary continuation handling;
- warnings and errors.

Counts must be reconcilable. For a defined extraction scope:

`detected rows = emitted rows + skipped rows + unresolved rows`

If the extractor cannot reliably determine the detected-row denominator, report it as unknown rather than claiming 100% completeness.

A blank cell is not automatically an error. Distinguish an intentionally blank source cell, a missing field in the extraction, a visually unreadable cell, and a parser failure.

## 9. Comparison methodology

A source-to-extraction comparison must declare:

- source format and extraction method;
- comparison scope (document, page, table, row, field);
- normalization rules, if any;
- comparison algorithm and version;
- fields excluded and reasons;
- known limitations.

Exact text equivalence is not the same as semantic equivalence. A normalized comparison may ignore harmless layout differences only if the normalization is explicit and the raw values remain available.

A comparison against text extracted from the same PDF using another library is useful diagnostic evidence, but is not fully independent corroboration of the PDF's visual content. Page-image inspection or a separate extraction route may provide additional evidence. Neither establishes issuer authenticity.

## 10. Privacy and repository boundary

- Original taxpayer documents, extracted real-case JSON, validation reports containing taxpayer data, and taxpayer-identifying digests stay outside the public repository.
- Public tests use synthetic identities, dates, identifiers, and values.
- Logs and exception messages must not print PAN, TAN, names, addresses, bank details, or transaction amounts from real cases.
- Reports shared for review should contain aggregate counts and redacted diagnostics only.
- Access control, encryption, retention, deletion, and audit logging for private storage require a separate implementation and operational review. This contract does not claim those controls already exist.

## 11. Failure handling

The system must fail visibly when:
- document bytes cannot be read or the digest cannot be computed;
- a page or table is skipped unexpectedly;
- row boundaries cannot be determined;
- a source field is malformed or ambiguous;
- a source locator is missing where required;
- extraction counts do not reconcile;
- the extractor version or schema is unknown.

A failure must not silently become a zero, a successful empty extraction, or a high-confidence observation.

Manual correction, if supported later, must create a new versioned observation or correction event with actor, timestamp, reason, prior value reference, and source locator. It must not rewrite the original observation.

## 12. Acceptance criteria

Before this contract is treated as implemented, tests and review must establish:

1. Identical source bytes produce the same digest; changed bytes produce a different digest.
2. Digest metadata is clearly distinguished from authenticity claims.
3. Each emitted observation can be traced to a document and extraction run.
4. Source locators remain distinct from internal observation IDs.
5. Continued tables across page boundaries do not reset or duplicate source row identity.
6. Raw values remain unchanged when normalized values are derived.
7. Missing, blank, malformed, unknown, skipped, and ambiguous fields are distinguishable.
8. Completeness counts reconcile or explicitly state why a denominator is unknown.
9. Re-running extraction records the extractor and schema versions.
10. Validation findings identify their method and scope.
11. A second extraction of the same PDF is not mislabeled as independent source corroboration.
12. Real taxpayer data is absent from committed fixtures and logs used in tests.

## 13. Implementation sequence

1. Review and approve this contract.
2. Define minimal typed document identity and extraction-run metadata.
3. Add source locator and field-level provenance without changing tax execution.
4. Add synthetic tests for digest, locator, transformation, and completeness invariants.
5. Validate page-boundary behaviour against private source material without committing it.
6. Add a controlled extraction adapter only after the contract tests pass.
7. Integrate with the existing EvidenceObservation ledger behind an explicit boundary.
8. Review privacy, failure behaviour, and regression tests before merge.

## 14. Explicit non-goals

- proving that a PDF was issued by the tax department;
- digital-signature or issuer authentication;
- legal interpretation or tax credit eligibility;
- deciding precedence between AIS, Form 16, and Form 26AS;
- aggregating or netting source rows;
- automatic correction of source data;
- production private-document storage or security certification;
- end-to-end tax filing or CPC acceptance prediction.
