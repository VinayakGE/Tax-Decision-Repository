# WP-02.9 — Evidence Lifecycle Provenance Integration

## Objective

Verify that typed source-locator metadata emitted by a source parser survives conversion into the evidence ledger, serialization to records, and reconstruction into typed observations.

## Contract

- Form 26AS parser observations retain their existing deterministic observation IDs.
- Typed source locators are preserved as sidecar provenance metadata.
- Legacy string locators remain available.
- Ledger serialization and reconstruction preserve observation order, IDs, values, and typed locator fields.
- Records created before typed locators existed remain reconstructable through the existing backward-compatible path.
- This milestone does not change tax-rule execution, reconciliation policy, or the legacy tax evidence schema.

## Validation

A synthetic Form 26AS regression test exercises the complete lifecycle:

Parser → EvidenceObservation reconstruction → EvidenceLedger → records → EvidenceObservation reconstruction → EvidenceLedger.

The test checks record count, observation identity, and typed table-row locator preservation.

## Scope limits

This is a lifecycle regression test over synthetic structured input. It does not establish PDF extraction accuracy, document authenticity, legal correctness, persistence guarantees, or production readiness. Private taxpayer documents and derived private extraction files are not used or committed.
