"""Deterministic, non-mutating reconciliation of explicitly comparable observations.

This module reports whether source observations agree. It does not select a
winning source or mutate tax evidence.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from typing import Iterable, Optional, Tuple

from engine.evidence import EvidenceObservation


POLICY_VERSION = "1.0.0"
VALID_STATUSES = {"MATCH", "MISMATCH", "MISSING_SOURCE", "DUPLICATE", "UNRESOLVED"}


def _non_empty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True)
class ReconciliationKey:
    """Caller-asserted semantic identity; no dimensions are inferred."""

    taxpayer_scope: str
    tax_period: str
    concept: str
    amount_basis: str
    currency: str = "INR"
    identity_dimensions: Tuple[Tuple[str, str], ...] = ()

    def __post_init__(self):
        for name in ("taxpayer_scope", "tax_period", "concept", "amount_basis", "currency"):
            object.__setattr__(self, name, _non_empty(getattr(self, name), name))
        dims = self.identity_dimensions
        if not isinstance(dims, tuple):
            raise ValueError("identity_dimensions must be a tuple of (name, value) pairs")
        normalized = []
        for item in dims:
            if not isinstance(item, tuple) or len(item) != 2:
                raise ValueError("identity_dimensions must contain (name, value) pairs")
            normalized.append((_non_empty(item[0], "identity dimension name"),
                               _non_empty(item[1], "identity dimension value")))
        if len({name for name, _ in normalized}) != len(normalized):
            raise ValueError("identity dimension names must be unique")
        object.__setattr__(self, "identity_dimensions", tuple(sorted(normalized)))


@dataclass(frozen=True)
class ReconciledValue:
    observation_id: str
    source_type: str
    value: Decimal


@dataclass(frozen=True)
class ReconciliationResult:
    reconciliation_id: str
    comparison_key: ReconciliationKey
    status: str
    observation_ids: Tuple[str, ...]
    normalized_values: Tuple[ReconciledValue, ...]
    tolerance: Decimal
    reason_code: str
    explanation: str
    policy_version: str = POLICY_VERSION


def _amount(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("observation value is not a numeric amount")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("observation value is not finite")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("observation value is not a valid amount")
    if not result.is_finite():
        raise ValueError("observation value is not finite")
    return result


def _result(key, status, observations, values, tolerance, reason_code, explanation):
    ids = tuple(sorted(o.observation_id for o in observations))
    payload = {
        "policy_version": POLICY_VERSION,
        "comparison_key": {
            "taxpayer_scope": key.taxpayer_scope,
            "tax_period": key.tax_period,
            "concept": key.concept,
            "amount_basis": key.amount_basis,
            "currency": key.currency,
            "identity_dimensions": key.identity_dimensions,
        },
        "observation_ids": ids,
        "status": status,
        "tolerance": str(tolerance),
        "reason_code": reason_code,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    rid = "REC-" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:24]
    return ReconciliationResult(
        reconciliation_id=rid, comparison_key=key, status=status,
        observation_ids=ids, normalized_values=tuple(sorted(
            values, key=lambda item: (item.source_type, item.observation_id))),
        tolerance=tolerance, reason_code=reason_code, explanation=explanation,
    )


def reconcile_observations(
    observations: Iterable[EvidenceObservation],
    comparison_key: ReconciliationKey,
    *,
    required_source_types: Tuple[str, ...],
    tolerance=0,
) -> ReconciliationResult:
    """Compare numeric observations under a caller-supplied semantic key.

    Source types are exact identifiers (e.g. 'form16_json', 'ais_json').
    The function intentionally does not infer whether two field paths mean
    the same thing; the caller owns that semantic assertion in comparison_key.
    """
    if not isinstance(comparison_key, ReconciliationKey):
        raise TypeError("comparison_key must be a ReconciliationKey")
    if not isinstance(required_source_types, tuple) or not required_source_types:
        raise ValueError("required_source_types must be a non-empty tuple")
    required = tuple(_non_empty(x, "required source type") for x in required_source_types)
    if len(set(required)) != len(required):
        raise ValueError("required_source_types must be unique")
    try:
        tol = _amount(tolerance)
    except ValueError as exc:
        raise ValueError("tolerance must be a finite non-negative amount") from exc
    if tol < 0:
        raise ValueError("tolerance must be a finite non-negative amount")

    items = tuple(observations)
    if any(not isinstance(o, EvidenceObservation) for o in items):
        raise TypeError("observations must contain EvidenceObservation instances")
    if len({o.observation_id for o in items}) != len(items):
        return _result(comparison_key, "DUPLICATE", items, (), tol,
                       "duplicate_observation_id", "The same observation ID was supplied more than once.")

    found = {o.source_type for o in items}
    missing = tuple(source for source in required if source not in found)
    if missing:
        return _result(comparison_key, "MISSING_SOURCE", items, (), tol,
                       "required_source_missing",
                       "Required source observation(s) missing: " + ", ".join(missing) + ".")
    unexpected = tuple(sorted(found - set(required)))
    if unexpected:
        return _result(comparison_key, "UNRESOLVED", items, (), tol,
                       "unexpected_source_type",
                       "Observation(s) from unrequested source type(s) were supplied: "
                       + ", ".join(unexpected) + ".")

    # Same source document + field + locator is a repeated source fact.
    source_identity = {}
    for item in items:
        identity = (item.source_type, item.source_document_id, item.field_path, item.locator)
        source_identity.setdefault(identity, []).append(item)
    repeated = [group for group in source_identity.values() if len(group) > 1]
    if repeated:
        return _result(comparison_key, "DUPLICATE", items, (), tol,
                       "duplicate_source_identity",
                       "Multiple observations share the same source-document field identity.")

    values = []
    try:
        for item in items:
            values.append(ReconciledValue(item.observation_id, item.source_type, _amount(item.value)))
    except ValueError as exc:
        return _result(comparison_key, "UNRESOLVED", items, (), tol,
                       "non_numeric_or_invalid_amount", str(exc) + ".")

    by_source = {v.source_type for v in values}
    if len(by_source) < 2:
        return _result(comparison_key, "UNRESOLVED", items, values, tol,
                       "insufficient_independent_sources",
                       "At least two distinct source types are required for reconciliation.")

    # Multiple rows from one source may be valid separate transactions or an
    # aggregate. Until a row-matching/aggregation policy exists, do not compare
    # those rows directly with another source's observation.
    source_counts = {source: sum(v.source_type == source for v in values)
                     for source in required}
    repeated_sources = tuple(source for source, count in source_counts.items() if count > 1)
    if repeated_sources:
        return _result(comparison_key, "UNRESOLVED", items, values, tol,
                       "multiple_observations_per_source_need_policy",
                       "Multiple observations exist for source type(s): "
                       + ", ".join(repeated_sources)
                       + ". Row matching or aggregation policy is required.")

    amounts = [v.value for v in values]
    if max(amounts) - min(amounts) <= tol:
        return _result(comparison_key, "MATCH", items, values, tol,
                       "amounts_within_tolerance",
                       "Comparable source amounts agree within the explicitly supplied tolerance.")
    return _result(comparison_key, "MISMATCH", items, values, tol,
                   "amounts_outside_tolerance",
                   "Comparable source amounts differ beyond the explicitly supplied tolerance.")
