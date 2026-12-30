"""Append-only, deterministic source observations for Jarviz evidence.

This module records extracted observations without deciding whether they are
legally correct or reconciled. Values are stored as canonical JSON so callers
cannot mutate the ledger through nested dict/list references.
"""
from dataclasses import dataclass
import hashlib
import json
from typing import Any, Iterable, Optional

from engine.locator import SourceLocator


def _canonical_json(value: Any) -> str:
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("observation value must be finite JSON data") from exc


@dataclass(frozen=True)
class EvidenceObservation:
    """One source-backed extracted value; not a validated tax conclusion."""

    observation_id: str
    source_document_id: str
    source_type: str
    field_path: str
    value_json: str
    extraction_method: str
    confidence: Optional[float] = None
    locator: Optional[str] = None
    typed_locator: Optional[SourceLocator] = None

    def __post_init__(self) -> None:
        """Validate even direct construction; never trust caller-supplied IDs."""
        for name, item in (
            ("observation_id", self.observation_id),
            ("source_document_id", self.source_document_id),
            ("source_type", self.source_type),
            ("field_path", self.field_path),
            ("extraction_method", self.extraction_method),
        ):
            if not isinstance(item, str) or not item.strip():
                raise ValueError(f"{name} must be a non-empty string")

        try:
            parsed_value = json.loads(self.value_json)
        except (TypeError, ValueError) as exc:
            raise ValueError("value_json must contain valid finite JSON") from exc
        canonical_value = _canonical_json(parsed_value)
        if canonical_value != self.value_json:
            raise ValueError("value_json must use canonical JSON encoding")

        if self.confidence is not None:
            if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)):
                raise ValueError("confidence must be a number between 0 and 1")
            if not 0 <= self.confidence <= 1:
                raise ValueError("confidence must be a number between 0 and 1")
        if self.locator is not None and not isinstance(self.locator, str):
            raise ValueError("locator must be a string or None")
        if self.typed_locator is not None and not isinstance(self.typed_locator, SourceLocator):
            raise ValueError("typed_locator must be a SourceLocator or None")

        identity = _canonical_json({
            "source_document_id": self.source_document_id,
            "source_type": self.source_type,
            "field_path": self.field_path,
            "value": parsed_value,
            "extraction_method": self.extraction_method,
            "confidence": self.confidence,
            "locator": self.locator,
        })
        expected_id = "EVO-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
        if self.observation_id != expected_id:
            raise ValueError("observation_id does not match observation content")

    @property
    def value(self) -> Any:
        """Return a fresh decoded value, preventing mutation of stored state."""
        return json.loads(self.value_json)

    @classmethod
    def create(
        cls,
        *,
        source_document_id: str,
        source_type: str,
        field_path: str,
        value: Any,
        extraction_method: str,
        confidence: Optional[float] = None,
        locator: Optional[str] = None,
        typed_locator: Optional[SourceLocator] = None,
    ) -> "EvidenceObservation":
        for name, item in (
            ("source_document_id", source_document_id),
            ("source_type", source_type),
            ("field_path", field_path),
            ("extraction_method", extraction_method),
        ):
            if not isinstance(item, str) or not item.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise ValueError("confidence must be a number between 0 and 1")
            if not 0 <= confidence <= 1:
                raise ValueError("confidence must be a number between 0 and 1")
        if locator is not None and not isinstance(locator, str):
            raise ValueError("locator must be a string or None")
        if typed_locator is not None and not isinstance(typed_locator, SourceLocator):
            raise ValueError("typed_locator must be a SourceLocator or None")

        value_json = _canonical_json(value)
        identity = _canonical_json({
            "source_document_id": source_document_id,
            "source_type": source_type,
            "field_path": field_path,
            "value": json.loads(value_json),
            "extraction_method": extraction_method,
            "confidence": confidence,
            "locator": locator,
        })
        observation_id = "EVO-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
        return cls(
            observation_id=observation_id,
            source_document_id=source_document_id,
            source_type=source_type,
            field_path=field_path,
            value_json=value_json,
            extraction_method=extraction_method,
            confidence=confidence,
            locator=locator,
            typed_locator=typed_locator,
        )

    @classmethod
    def from_record(cls, record: dict) -> "EvidenceObservation":
        """Reconstruct legacy or typed-locator records without changing identity."""
        if not isinstance(record, dict):
            raise TypeError("observation record must be a dict")
        typed_data = record.get("typed_locator")
        typed_locator = SourceLocator(**typed_data) if typed_data is not None else None
        value_json = _canonical_json(record.get("value"))
        return cls(
            observation_id=record["observation_id"],
            source_document_id=record["source_document_id"],
            source_type=record["source_type"],
            field_path=record["field_path"],
            value_json=value_json,
            extraction_method=record["extraction_method"],
            confidence=record.get("confidence"),
            locator=record.get("locator"),
            typed_locator=typed_locator,
        )


class EvidenceLedger:
    """Append-only in-memory ledger with deterministic duplicate protection."""

    def __init__(self, observations: Iterable[EvidenceObservation] = ()):
        self._observations = []
        self._ids = set()
        for observation in observations:
            self.append(observation)

    def append(self, observation: EvidenceObservation) -> None:
        if not isinstance(observation, EvidenceObservation):
            raise TypeError("ledger accepts EvidenceObservation instances only")
        if observation.observation_id in self._ids:
            raise ValueError(f"duplicate observation: {observation.observation_id}")
        self._observations.append(observation)
        self._ids.add(observation.observation_id)

    @property
    def observations(self) -> tuple:
        return tuple(self._observations)

    def for_field(self, field_path: str) -> tuple:
        return tuple(o for o in self._observations if o.field_path == field_path)

    def to_records(self) -> list:
        return [
            {
                "observation_id": o.observation_id,
                "source_document_id": o.source_document_id,
                "source_type": o.source_type,
                "field_path": o.field_path,
                "value": o.value,
                "extraction_method": o.extraction_method,
                "confidence": o.confidence,
                "locator": o.locator,
                "typed_locator": o.typed_locator.to_record() if o.typed_locator else None,
            }
            for o in self._observations
        ]
