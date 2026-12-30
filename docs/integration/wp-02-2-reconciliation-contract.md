# WP-02.2 — Evidence Reconciliation Contract

**Status:** implemented on `feature/wp-02-2-reconciliation-contract`; pending merge review  
**Target branch:** `feature/wp-02-2-reconciliation-contract`  
**Baseline:** `main` after WP-02.1  
**Scope:** define how independently sourced observations are compared. This contract does not change tax calculations, decide legal source authority, or promote a source value into validated tax evidence.

## 1. Purpose

Reconciliation answers a narrow question:

> Do observations that are expected to describe the same fact agree, after their identity, period, unit, and semantic basis have been aligned?

It does not answer whether a document is authentic, whether an amount is legally taxable, or which source must prevail when sources disagree.

## 2. Core data model

Reconciliation consumes `EvidenceObservation` records. It must not mutate or delete them.

A comparison is eligible only when the caller supplies or the observation metadata establishes:

- taxpayer/case scope;
- assessment year or financial year;
- comparison concept (for example, salary gross, TDS credit, interest income);
- amount basis and unit (rupees; gross/net/credited/deducted as applicable);
- identity dimensions required for that concept (such as TAN, section, employer, account, or transaction reference).

The current WP-02.1 observation model does not yet carry all these dimensions as first-class fields. WP-02.2 implementation must therefore either introduce a typed comparison key/metadata contract or encode a rigorously documented structured field path. It must not infer missing dimensions from display names.

## 3. Source semantics and safe comparison boundaries

### 3.1 Form 16 and Form 26AS — salary TDS

Potentially comparable values:
- Form 16 TDS deducted for an employer/TAN and relevant financial year;
- Form 26AS TDS credit for the same TAN, section 192, and financial year.

Comparison key: taxpayer + financial year + TAN + section + currency.

Do not compare employer names alone. Names can vary or be anonymized. Do not sum rows until duplicate/statement-line semantics are understood. A Form 16 certificate and Form 26AS credit may differ because of timing, correction statements, reporting, or credit availability; a mismatch is a finding, not an automatic defect.

### 3.2 Form 16 and AIS — salary

A salary comparison is permitted only when both observations describe the same salary concept and period. Gross salary in Form 16 must not be compared blindly with an AIS salary figure whose definition or aggregation basis is not established.

Before comparing, define the AIS field semantics and whether it represents reported gross salary, employer-reported information, or another amount. If semantic equivalence is not established, return `UNRESOLVED`, not `MISMATCH`.

### 3.3 AIS and Form 26AS — TDS

AIS TDS information and Form 26AS TDS credit may be compared when taxpayer, financial year, TAN, section, and amount basis align. Preserve the original source labels. Do not assume AIS is a substitute for Form 26AS or that either is always complete/current.

### 3.4 Other income

Interest, dividend, rent, and other income observations may be compared only with an explicitly defined concept and period. TDS deducted on income is not the same fact as the income amount. Never compare TDS amount with gross income.

## 4. Reconciliation outcomes

Every comparison produces one of these statuses:

| Status | Meaning |
|---|---|
| `MATCH` | Comparable observations agree within the declared tolerance. |
| `MISMATCH` | Comparable observations differ beyond the declared tolerance. |
| `MISSING_SOURCE` | A required source observation is absent for the comparison requested. |
| `DUPLICATE` | Multiple observations appear to represent the same source fact under the same source identity key. |
| `UNRESOLVED` | The comparison cannot safely be made because identity, period, concept, amount basis, or source semantics are incomplete/ambiguous. |

A comparison record must retain the observation IDs, comparison key, status, applied tolerance, and a human-readable reason. It must not overwrite an observation.

## 5. Matching and tolerance policy

1. Exact matching is the default for rupee-denominated integer values.
2. A non-zero tolerance must be explicitly supplied by a concept-specific policy and recorded in the result.
3. Never apply a global tolerance across all tax fields.
4. Rounding differences must be distinguished from reporting-period, timing, and semantic differences.
5. Do not normalize away source values. Store normalized comparison values separately from raw observations.
6. Do not aggregate multiple rows until the aggregation rule and duplicate semantics are explicit.

## 6. Duplicate handling

A duplicate is not merely two equal amounts. Duplicate detection requires a source-specific identity key, such as source document + row/transaction identifier, or a documented composite key.

Two equal TDS amounts from the same TAN may be legitimate separate credits. They must not be collapsed solely because their values match.

When identity is insufficient, classify as `UNRESOLVED`, not `DUPLICATE`.

## 7. No automatic source precedence

WP-02.2 must not encode a universal ranking such as Form 16 > Form 26AS > AIS.

A source may be more relevant for one fact and less relevant for another. Source authority, legal effect, correction status, and filing context require separate, explicit policy supported by current primary material and professional review.

Reconciliation reports facts and differences; it does not silently choose a winning value.

## 8. Relationship to existing Jarviz evidence

The existing engine input schema includes `tds_credits_from_26AS`. However, `AISParser` currently populates this field from the AIS parser's `tds_entries`. That naming/provenance conflation must be treated as a known integration risk.

WP-02.2 must preserve the original source type and must not label AIS-derived observations as Form 26AS observations. A later parser integration change should resolve this explicitly without silently changing existing tax outputs.

The current `Form16Parser` and `AISParser` produce normalized evidence plus `ParseTrace`; the pipeline's existing trace-handling limitations remain outside this contract. Parser integration must be separately designed.

## 9. Required reconciliation result shape

The implementation should define a typed immutable result with at least:

- `reconciliation_id` — deterministic from comparison policy/version, key, and observation IDs;
- `comparison_key` — structured identity and semantic dimensions;
- `status` — one of the five statuses above;
- `observation_ids` — all observations considered;
- `normalized_values` — comparison values, retaining source association;
- `tolerance` — explicit amount tolerance, including zero;
- `reason_code` — stable machine-readable reason;
- `explanation` — concise human-readable explanation;
- `policy_version` — version of the comparison policy.

The result must be reproducible for the same inputs and policy version.

## 10. Initial acceptance tests

Before integration with parsers or tax execution, the reconciliation module must demonstrate:

1. Same concept, same key, equal amounts → `MATCH`.
2. Same concept, same key, amounts outside tolerance → `MISMATCH`.
3. Required source absent → `MISSING_SOURCE`.
4. Ambiguous period or semantic basis → `UNRESOLVED`.
5. Same amount but distinct valid transaction identities → not falsely marked duplicate.
6. Same source fact repeated under the same identity key → `DUPLICATE`.
7. TDS and income amounts are never compared as equivalent concepts.
8. Source observations remain unchanged after reconciliation.
9. Input ordering does not change deterministic result identity.
10. A mismatch never causes automatic source selection or tax-evidence mutation.

## 10.1 Implemented guardrails

The initial runtime implementation supports exactly one observation per required source type. If a required source type has multiple observations, the result is `UNRESOLVED` with reason code `multiple_observations_per_source_need_policy`. No row aggregation or row-to-row matching is inferred.

Observations from source types not listed in `required_source_types` return `UNRESOLVED` with reason code `unexpected_source_type`.

These restrictions are deliberate until explicit row-matching and aggregation policies are designed and tested.

## 11. Out of scope

- OCR or PDF extraction;
- authenticity verification or digital-signature validation;
- tax-law interpretation or source precedence;
- automatic conflict resolution;
- automatic changes to `classified_income` or `tds_credits_from_26AS`;
- parser/pipeline integration;
- persistent storage;
- CPC acceptance prediction.

## 12. Implementation sequence

1. Review and approve this contract.
2. Define typed comparison key and reconciliation result.
3. Implement deterministic pure reconciliation functions.
4. Add adversarial and permutation tests.
5. Test against synthetic fixtures with explicit source semantics.
6. Only then map real Form 16/AIS/Form 26AS parser observations into the contract.
