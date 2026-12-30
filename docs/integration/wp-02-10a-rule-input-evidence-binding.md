# WP-02.10A — Rule Input Evidence Binding Contract

## Objective

Define an explicit, deterministic contract for associating a rule input with its provenance. This milestone does not automatically infer or attach bindings during rule execution.

## Binding record

Each immutable record contains:
- rule ID and context input key;
- zero or more source observation IDs;
- a binding method;
- a verification status;
- upstream rule IDs when the value is derived;
- a deterministic content-addressed binding ID.

## Binding methods and constraints

| Method | Required references | Allowed status |
|---|---|---|
| `direct_evidence` | One or more observation IDs | verified or unverified |
| `derived_rule_output` | One or more upstream rule IDs | unverified |
| `manual_assertion` | No evidence or rule references | unverified |
| `unlinked` | No references | unlinked |

A verified direct binding means the association between the input and listed observation IDs has been explicitly verified. It does not certify source authenticity, extraction accuracy, legal meaning, or tax correctness.

Derived and manual values cannot be marked verified under this initial contract. A future lifecycle may define how upstream lineage is verified.

## Safety invariants

- No field-name matching or other automatic inference.
- No fabricated observation IDs or upstream rule IDs.
- Missing provenance is represented explicitly as `unlinked`.
- Binding records are immutable and deterministic.
- Serialization round-trips preserve all fields.
- This module is not connected to the rule executor or explanation renderer in this milestone.
- No tax computation, reconciliation, parser behaviour, or legacy evidence schema changes.

## Validation

Synthetic unit tests cover direct, derived, manual, and unlinked forms; invalid combinations; duplicate references; deterministic IDs; tamper detection; and serialization round-trip.

## Scope limits

This contract does not establish that referenced IDs exist in a ledger, that a rule actually consumed the stated input, or that the linked source supports the value. Those require a later integration layer with explicit runtime capture and referential-integrity checks.
