# Jarviz — itr-wala Capability Adaptation Contract

**Work package:** WP-00 — Baseline and Integration Contracts  
**Target branch:** `integration/itr-wala-capability-adaptation`  
**Baseline commit:** `a058e628cab81c63b9c424cbd61acc015ada47b9`  
**Status:** Baseline contract; implementation not yet authorized  
**Scope:** Architecture, interfaces, verification boundaries and integration governance.

---

## 1. Purpose

Adapt selected capabilities from `karanb192/itr-wala` to strengthen Jarviz's evidence validation, reconciliation, statutory-year handling and verification methodology.

Jarviz remains the primary decision system. External capabilities may validate, challenge or extend Jarviz; they do not automatically become Jarviz's source of truth.

The integration must improve decision reliability without introducing a second uncontrolled calculation authority.

## 2. Verified Jarviz baseline

The inspected execution path is:

`Case JSON → ManualParser → EvidenceObject → Rule Scheduler → Rule Executor → Explanation → HTML Report`

Relevant components include:

- `engine/pipeline.py`: pipeline orchestration.
- `engine/parsers/__init__.py`: `EvidenceObject`, `ParseTrace` and parser interface.
- `engine/scheduler.py`: dependency-ordered rule scheduling.
- `engine/executor.py`: deterministic rule execution.
- `engine/specs.py`: executable rule registry.
- `dvf/runners/golden.py`: golden-master comparisons.
- `dvf/runners/mutation.py`: mutation testing.
- `docs/real-case-schema.md`: frozen AY2025-26 real-case schema.
- `cases/real/RC-0001.json`: first real-case validation record, currently marked unverified.

### 2.1 Observed integration risks

1. **Provenance is not preserved through execution.** The pipeline constructs an `EvidenceObject` but passes only `evidence_obj.evidence` to `execute()`. The `ParseTrace` is not propagated into the execution context.
2. **AIS integrity claims are not demonstrated.** The inspected AIS parser hardcodes `evidence_integrity_checks_passed` and `income_classification_complete` to `True`. The parser's classification behavior does not itself establish that all source income has been captured or reconciled.
3. **The real-case schema uses manually supplied integrity flags.** A boolean in a case file is not proof that the underlying checks ran.
4. **Documentation and runtime have drifted.** The README describes a seven-object knowledge repository, while the inspected runtime includes a Python rule pipeline and DVF. Documentation and runtime status should be reported separately.
5. **Historical milestone figures are not fresh test results.** M1 records 107 tests and 16 golden masters as of its declaration. These counts must not be presented as current execution results without running the suite.
6. **Real-case records can expose data-contract mismatches.** RC-0001 records an adjustment made because the engine expected an `amount` field while the case initially supplied `presumptive_income`. Such normalization expectations must be explicit and tested.

These observations support strengthening the evidence boundary before expanding calculation coverage.

## 3. Integration target

Proposed logical flow:

`Source Documents → Input Validation → Reconciliation → Jarviz EvidenceObject → Existing Rule Scheduler → Existing Rule Executor → Decision Explanation`

Independent reference calculations and additional test generation belong in the verification harness, not as an implicit replacement for the production executor.

The existing scheduler, executor, EvidenceObject model, real-case methodology and DVF remain in place unless a separately reviewed architecture decision authorizes a change.

## 4. Capability adaptation matrix

| Capability | itr-wala source | Proposed Jarviz destination | Priority |
|---|---|---|---|
| Strict input validation | `validate_income.py` | Validation adapter | P0 |
| Document reconciliation | Form 16/AIS/26AS checks | Evidence validation layer | P0 |
| Provenance preservation | Jarviz ParseTrace contract | Pipeline/context contract | P0 |
| Evidence-integrity verification | Cross-check patterns | Evidence integrity layer | P0 |
| Tax-year configuration | `tax_years.py` | Versioned statutory configuration | P0 |
| Property-based testing | `fuzz_engine.py` | DVF extension | P1 |
| Independent golden tests | itr-wala test patterns | Jarviz verification suite | P1 |
| Additional tax categories | `tax_engine.py` | Future modular rule candidates | P2 |
| Filing workflow and user experience | itr-wala workflow | Deferred | Out of initial scope |

Priorities describe proposed sequencing, not implementation authorization.

## 5. Mandatory interface contracts

### 5.1 Input validation

Every external or manually supplied structured input must be validated before execution.

Minimum requirements:

- Reject unknown fields unless explicitly allowed by the active schema.
- Validate required fields and types.
- Reject non-finite numeric values and invalid numeric representations.
- Distinguish missing, zero, null and not-applicable values.
- Preserve validation errors separately from warnings.
- Block computation when a critical validation error exists.
- Preserve the schema/version used to validate the input.

A warning must not silently become a successful validation.

### 5.2 Evidence reconciliation

Reconciliation must compare appropriate fields across available sources.

Examples include:

- Form 16 salary and employer identifiers against AIS/26AS records.
- TDS amounts and deductor identifiers across documents.
- Income classifications against available AIS entries.
- Duplicate or overlapping evidence entries.
- Missing document coverage.

Each reconciliation result must record:

- Check identifier.
- Sources compared.
- Fields compared.
- Observed values or privacy-safe references to them.
- Result: `pass`, `fail`, `inconclusive` or `not_applicable`.
- Severity.
- Explanation.
- Evidence references.

A missing source must not be treated as a successful match. A reconciliation pass only establishes the specific consistency tested; it does not prove that the taxpayer's complete income has been disclosed.

### 5.3 Provenance

Every material input used by a decision should be traceable to its origin.

Minimum provenance fields:

- Source identifier and document type.
- Extraction method.
- Extracted field.
- Original value or protected reference.
- Normalized value, if applicable.
- Extraction confidence/status.
- Warnings.
- Validation and reconciliation results.

The current `ParseTrace` is a starting point, not yet a complete field-level provenance contract.

### 5.4 Tax-year compatibility

No calculation may execute under an implicitly assumed tax year.

Every year-dependent calculation must declare:

- Financial year.
- Assessment year.
- Applicable statutory framework.
- Effective dates.
- Rule/configuration version.
- Source authority.
- Unsupported-year behavior.

A year mismatch must fail closed. Outputs from different financial years must not be compared as equivalent scenarios.

### 5.5 Calculation authority

The itr-wala engine may initially be used as an independent reference implementation.

Its output is not automatically legal ground truth.

Before a calculation capability is adopted into Jarviz:

1. Identify the governing statutory provision and effective period.
2. Derive expected results independently from authoritative material.
3. Create hand-derived golden tests.
4. Compare both implementations on aligned inputs and tax years.
5. Classify disagreements.
6. Review the rule and its effective date.
7. Approve adoption through a documented decision.

Agreement between two engines does not prove that either engine is legally correct. The LLM must not become the arithmetic authority.

## 6. Disagreement classification

Differences must not be reduced to pass/fail.

| Classification | Meaning |
|---|---|
| True Match | Both systems agree within defined tolerance |
| Accepted Mismatch | Difference is understood and intentionally accepted |
| Rule Gap | Required logic is not implemented |
| Defect | Implemented logic produces an incorrect result |
| Evidence Gap | Required evidence is absent or insufficient |
| Interpretation Gap | Legal or factual interpretation needs resolution |
| Year/Version Mismatch | Systems apply different statutory versions |
| Reference Error | Comparison or expected result is itself incorrect |

The objective is not to maximize agreement with itr-wala. It is to ensure every observed disagreement receives a defensible classification and disposition.

## 7. Initial integration test contracts

| Test ID | Scenario | Expected behavior |
|---|---|---|
| INT-001 | Unknown input field | Reject or explicitly quarantine according to schema policy |
| INT-002 | Invalid numeric value | Reject before computation |
| INT-003 | Form 16 and 26AS TDS mismatch | Flag reconciliation failure or inconclusive state; do not claim a match |
| INT-004 | AIS income not classified | Report an evidence/classification gap |
| INT-005 | Duplicate TDS entry | Detect potential double counting |
| INT-006 | Missing provenance trace | Do not claim complete provenance |
| INT-007 | Unsupported tax year | Fail closed |
| INT-008 | Corrected evidence | Preserve prior decision and support controlled rerun |
| INT-009 | Calculation changes by ₹1 | Relevant regression test detects the change where the expected result is sensitive to it |
| INT-010 | Deliberately corrupted tax constant | Relevant mutation test detects it |

These are proposed contracts, not claims that tests already exist or pass.

## 8. Privacy and security boundaries

- Do not place real PAN, Aadhaar, bank-account numbers or unredacted tax documents in public issues, PRs, fixtures or test logs.
- Use anonymized and minimized evidence in test cases.
- Keep raw-document retention and access policy separate from derived evidence records.
- Do not claim fully local processing unless every document-processing component is demonstrably local.
- Ensure error messages and test artifacts do not leak source-document contents.
- Preserve itr-wala's applicable MIT license and attribution notices when copying or adapting its code or substantial material. Review file-level notices before any code is imported.

## 9. Non-negotiable boundaries

The integration must not:

- Replace Jarviz's scheduler or executor without an approved architecture decision.
- Import external tax constants as legally verified facts.
- Mix assessment years in one calculation.
- Treat missing evidence as verified evidence.
- Treat parser confidence as legal correctness.
- Remove existing golden masters or real-case records to make comparisons pass.
- Rewrite historical real-case expectations without preserving the reason and source.
- Introduce an LLM as the arithmetic authority.
- Expand into filing automation before decision and evidence boundaries are validated.

## 10. WP-00 acceptance criteria

WP-00 is complete when:

1. The Jarviz baseline and target branch are recorded.
2. The current execution and evidence interfaces are documented.
3. The capability adaptation matrix is agreed.
4. Input, reconciliation, provenance and tax-year contracts are agreed.
5. The disagreement taxonomy is agreed.
6. Initial integration test contracts are agreed.
7. Deferred scope and prohibited architectural changes are explicit.

No production calculation behavior changes are part of WP-00.

## 11. Subsequent work packages

| Work package | Proposed scope |
|---|---|
| WP-00 | Baseline and integration contracts |
| WP-01 | Strict input validation adapter |
| WP-02 | Evidence reconciliation and provenance |
| WP-03 | Tax-year configuration and statutory versioning |
| WP-04 | Differential, golden and fuzz verification |
| WP-05 | Selective tax capability expansion |

Each work package requires its own review and acceptance gate before implementation.

## 12. First implementation experiment

The smallest useful integration experiment is a deliberately mismatched Form 16 versus 26AS TDS case.

Expected behavior:

1. Preserve both source values and their provenance.
2. Identify the exact reconciliation check that failed.
3. Report a mismatch rather than a successful integrity flag.
4. Prevent or qualify downstream decision output according to severity.
5. Preserve the original case and evidence for audit.
6. Produce a deterministic test that reproduces the result.

This tests whether the integration improves decision reliability rather than merely adding calculation categories.

---

**WP-00 status:** Documentation baseline only. No engine, tax-rule, fixture or schema behavior is changed by this work package.
