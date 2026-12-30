# WP-02.10B — Runtime Rule Input Capture Contract

## Objective

Capture the context inputs a rule actually reads during execution. A declared
`RuleSpec.requires` list is a precondition contract; it is not proof that the
rule consumed every declared input.

## Capture record

For each `EvidenceContext.get(key)` performed while a rule is executing, record:
- the executing rule ID;
- the context key requested;
- whether the key existed at read time;
- a SHA-256 fingerprint of the value returned, when the value can be encoded as
  strict canonical JSON;
- an explicit fingerprint status when canonical JSON encoding is unavailable.

Raw values are not copied into the capture record. The context remains the
source of values used by rule code.

## Runtime boundaries

- Capture begins immediately before a rule function is invoked and ends
  immediately after it returns or raises.
- Reads made during the invocation are attributed to that rule only.
- Reads made during dependency checks before invocation are not attributed to
  the rule.
- Repeated reads are preserved in order; this records actual access behaviour.
- A missing optional key read with `get` is recorded as absent.
- Reads outside an active rule invocation are not captured.
- Capture metadata is separate from taxpayer evidence and does not alter the
  evidence snapshot, rule outputs, scheduling, or tax calculations.

## Integrity and limitations

A fingerprint is a content fingerprint, not proof of source authenticity,
extraction correctness, legal meaning, or causal correctness. Unsupported
runtime values must be marked as not fingerprinted rather than stringified
using unstable or potentially sensitive representations.

This milestone does not attach evidence observation IDs to reads, infer
provenance bindings, persist records, or change the report renderer. Those
require later referential-integrity and lifecycle work.

## Validation

Synthetic tests must prove that actual reads are captured, declared-but-unused
inputs are not reported as consumed, optional missing reads are represented,
repeated reads retain order, exceptions close the capture scope, fingerprints
are deterministic, unsupported values do not leak raw representations, and
capture metadata does not pollute the evidence snapshot.
