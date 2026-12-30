"""Explicit provenance bindings between rule inputs and evidence observations.

Bindings are declarations, not inferred links. They do not change rule execution
or prove that an observation is legally correct.
"""
from dataclasses import dataclass
import hashlib
import json
from typing import Tuple


BINDING_METHODS = frozenset({
    "direct_evidence",
    "derived_rule_output",
    "manual_assertion",
    "unlinked",
})
VERIFICATION_STATUSES = frozenset({"verified", "unverified", "unlinked"})


def _nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True)
class RuleInputEvidenceBinding:
    """One explicit association for a single input consumed by a rule."""

    binding_id: str
    rule_id: str
    context_key: str
    observation_ids: Tuple[str, ...]
    binding_method: str
    verification_status: str
    upstream_rule_ids: Tuple[str, ...] = ()

    def __post_init__(self):
        _nonempty(self.binding_id, "binding_id")
        _nonempty(self.rule_id, "rule_id")
        _nonempty(self.context_key, "context_key")
        if self.binding_method not in BINDING_METHODS:
            raise ValueError("unsupported binding_method")
        if self.verification_status not in VERIFICATION_STATUSES:
            raise ValueError("unsupported verification_status")
        for name, values in (
            ("observation_ids", self.observation_ids),
            ("upstream_rule_ids", self.upstream_rule_ids),
        ):
            if not isinstance(values, tuple):
                raise ValueError(f"{name} must be a tuple")
            if any(not isinstance(value, str) or not value.strip() for value in values):
                raise ValueError(f"{name} must contain non-empty strings")
            if len(set(values)) != len(values):
                raise ValueError(f"{name} must not contain duplicates")

        if self.binding_method == "direct_evidence":
            if not self.observation_ids or self.upstream_rule_ids:
                raise ValueError("direct_evidence requires observation_ids only")
            if self.verification_status == "unlinked":
                raise ValueError("direct_evidence cannot have unlinked status")
        elif self.binding_method == "derived_rule_output":
            if not self.upstream_rule_ids or self.observation_ids:
                raise ValueError("derived_rule_output requires upstream_rule_ids only")
            if self.verification_status == "verified":
                raise ValueError("derived_rule_output cannot be marked verified by this contract")
        elif self.binding_method == "manual_assertion":
            if self.observation_ids or self.upstream_rule_ids:
                raise ValueError("manual_assertion cannot claim evidence or rule lineage")
            if self.verification_status == "verified":
                raise ValueError("manual_assertion cannot be marked verified by this contract")
        else:
            if self.observation_ids or self.upstream_rule_ids:
                raise ValueError("unlinked binding cannot contain provenance references")
            if self.verification_status != "unlinked":
                raise ValueError("unlinked binding must have unlinked status")

        expected = self._expected_id()
        if self.binding_id != expected:
            raise ValueError("binding_id does not match binding content")

    def _identity(self):
        return {
            "rule_id": self.rule_id,
            "context_key": self.context_key,
            "observation_ids": self.observation_ids,
            "binding_method": self.binding_method,
            "verification_status": self.verification_status,
            "upstream_rule_ids": self.upstream_rule_ids,
        }

    def _expected_id(self):
        encoded = json.dumps(self._identity(), sort_keys=True, separators=(",", ":"))
        return "RIB-" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:24]

    @classmethod
    def create(
        cls, *, rule_id, context_key, observation_ids=(),
        binding_method, verification_status, upstream_rule_ids=(),
    ):
        identity = {
            "rule_id": _nonempty(rule_id, "rule_id"),
            "context_key": _nonempty(context_key, "context_key"),
            "observation_ids": tuple(observation_ids),
            "binding_method": binding_method,
            "verification_status": verification_status,
            "upstream_rule_ids": tuple(upstream_rule_ids),
        }
        encoded = json.dumps(identity, sort_keys=True, separators=(",", ":"))
        binding_id = "RIB-" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:24]
        return cls(binding_id=binding_id, **identity)

    def to_record(self):
        return {
            "binding_id": self.binding_id,
            "rule_id": self.rule_id,
            "context_key": self.context_key,
            "observation_ids": list(self.observation_ids),
            "binding_method": self.binding_method,
            "verification_status": self.verification_status,
            "upstream_rule_ids": list(self.upstream_rule_ids),
        }

    @classmethod
    def from_record(cls, record):
        if not isinstance(record, dict):
            raise TypeError("binding record must be a dict")
        return cls(
            binding_id=record["binding_id"],
            rule_id=record["rule_id"],
            context_key=record["context_key"],
            observation_ids=tuple(record.get("observation_ids", ())),
            binding_method=record["binding_method"],
            verification_status=record["verification_status"],
            upstream_rule_ids=tuple(record.get("upstream_rule_ids", ())),
        )
