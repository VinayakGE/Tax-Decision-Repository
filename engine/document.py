"""Document identity and extraction-run provenance.

This module records file-byte identity and extraction metadata. It does not
authenticate issuers, validate tax content, or persist source documents.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Optional


def _nonempty(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")


def _utc_timestamp(value: str) -> None:
    _nonempty("ingested_at", value)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("ingested_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("ingested_at must include a timezone")
    if parsed.utcoffset().total_seconds() != 0:
        raise ValueError("ingested_at must be UTC")


@dataclass(frozen=True)
class DocumentIdentity:
    """Identity metadata for exact source bytes; digest is not authenticity."""

    source_document_id: str
    sha256: str
    byte_length: int
    media_type: str
    file_extension: str
    ingested_at: str
    case_ref: Optional[str] = None

    def __post_init__(self) -> None:
        for name in ("source_document_id", "media_type", "file_extension"):
            _nonempty(name, getattr(self, name))
        if self.case_ref is not None:
            _nonempty("case_ref", self.case_ref)
        if not isinstance(self.sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("sha256 must be 64 lowercase hexadecimal characters")
        if isinstance(self.byte_length, bool) or not isinstance(self.byte_length, int) or self.byte_length < 0:
            raise ValueError("byte_length must be a non-negative integer")
        _utc_timestamp(self.ingested_at)

    @classmethod
    def from_bytes(
        cls,
        content: bytes,
        *,
        source_document_id: str,
        media_type: str,
        file_extension: str,
        ingested_at: Optional[str] = None,
        case_ref: Optional[str] = None,
    ) -> "DocumentIdentity":
        if not isinstance(content, bytes):
            raise TypeError("content must be bytes")
        timestamp = ingested_at or datetime.now(timezone.utc).isoformat()
        return cls(
            source_document_id=source_document_id,
            sha256=hashlib.sha256(content).hexdigest(),
            byte_length=len(content),
            media_type=media_type,
            file_extension=file_extension,
            ingested_at=timestamp,
            case_ref=case_ref,
        )


@dataclass(frozen=True)
class ExtractionRun:
    """Versioned record of one extraction attempt, including partial/failure."""

    extraction_run_id: str
    source_document_id: str
    source_sha256: Optional[str]
    extractor_name: str
    extractor_version: str
    schema_version: str
    configuration_id: str
    started_at: str
    status: str
    output_sha256: Optional[str] = None
    warning_count: int = 0
    error_count: int = 0

    STATUSES = frozenset({"SUCCESS", "PARTIAL", "FAILED", "UNSUPPORTED", "REVIEW_REQUIRED"})

    def __post_init__(self) -> None:
        for name in (
            "extraction_run_id", "source_document_id", "extractor_name",
            "extractor_version", "schema_version", "configuration_id",
        ):
            _nonempty(name, getattr(self, name))
        _utc_timestamp(self.started_at)
        if self.status not in self.STATUSES:
            raise ValueError("unsupported extraction status")
        for name in ("source_sha256", "output_sha256"):
            digest = getattr(self, name)
            if digest is not None and (
                not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            ):
                raise ValueError(f"{name} must be a SHA-256 hex digest or None")
        for name in ("warning_count", "error_count"):
            count = getattr(self, name)
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise ValueError(f"{name} must be a non-negative integer")

    @classmethod
    def create(
        cls,
        *,
        source_document_id: str,
        source_sha256: Optional[str],
        extractor_name: str,
        extractor_version: str,
        schema_version: str,
        configuration_id: str,
        started_at: str,
        status: str,
        output_sha256: Optional[str] = None,
        warning_count: int = 0,
        error_count: int = 0,
    ) -> "ExtractionRun":
        identity = {
            "source_document_id": source_document_id,
            "source_sha256": source_sha256,
            "extractor_name": extractor_name,
            "extractor_version": extractor_version,
            "schema_version": schema_version,
            "configuration_id": configuration_id,
            "started_at": started_at,
            "status": status,
            "output_sha256": output_sha256,
            "warning_count": warning_count,
            "error_count": error_count,
        }
        canonical = json.dumps(identity, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        run_id = "EXR-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
        return cls(extraction_run_id=run_id, **identity)
