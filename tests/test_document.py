import hashlib
import pytest

from engine.document import DocumentIdentity, ExtractionRun


STAMP = "2026-12-30T10:00:00+00:00"


def test_document_identity_hashes_exact_bytes():
    content = b"synthetic source bytes"
    item = DocumentIdentity.from_bytes(
        content, source_document_id="DOC-001", media_type="application/pdf",
        file_extension=".pdf", ingested_at=STAMP, case_ref="CASE-SYN-001",
    )
    assert item.sha256 == hashlib.sha256(content).hexdigest()
    assert item.byte_length == len(content)


def test_identical_bytes_have_identical_digest():
    args = dict(source_document_id="DOC-001", media_type="application/pdf",
                file_extension=".pdf", ingested_at=STAMP)
    a = DocumentIdentity.from_bytes(b"same", **args)
    b = DocumentIdentity.from_bytes(b"same", **args)
    assert a.sha256 == b.sha256


def test_changed_bytes_have_different_digest():
    args = dict(source_document_id="DOC-001", media_type="application/pdf",
                file_extension=".pdf", ingested_at=STAMP)
    a = DocumentIdentity.from_bytes(b"version one", **args)
    b = DocumentIdentity.from_bytes(b"version two", **args)
    assert a.sha256 != b.sha256


def test_digest_does_not_claim_authenticity():
    item = DocumentIdentity.from_bytes(
        b"anything", source_document_id="DOC-001",
        media_type="application/pdf", file_extension=".pdf", ingested_at=STAMP,
    )
    assert not hasattr(item, "authentic")
    assert not hasattr(item, "issuer_verified")


@pytest.mark.parametrize("content", ["text", bytearray(b"x"), None])
def test_document_identity_requires_bytes(content):
    with pytest.raises(TypeError):
        DocumentIdentity.from_bytes(
            content, source_document_id="DOC-001",
            media_type="application/pdf", file_extension=".pdf", ingested_at=STAMP,
        )


@pytest.mark.parametrize("timestamp", ["2026-12-30T10:00:00", "not-a-date", "2026-12-30T10:00:00+05:30"])
def test_document_identity_requires_timezone_aware_utc_timestamp(timestamp):
    with pytest.raises(ValueError):
        DocumentIdentity.from_bytes(
            b"x", source_document_id="DOC-001",
            media_type="application/pdf", file_extension=".pdf", ingested_at=timestamp,
        )


def test_document_identity_rejects_invalid_digest_and_length():
    with pytest.raises(ValueError):
        DocumentIdentity("DOC-001", "bad", 1, "application/pdf", ".pdf", STAMP)
    with pytest.raises(ValueError):
        DocumentIdentity("DOC-001", "0" * 64, -1, "application/pdf", ".pdf", STAMP)


def make_run(**overrides):
    data = dict(
        source_document_id="DOC-001", source_sha256="a" * 64,
        extractor_name="pdf-table-extractor", extractor_version="1.0",
        schema_version="26as-v1", configuration_id="default-v1",
        started_at=STAMP, status="SUCCESS", output_sha256="b" * 64,
    )
    data.update(overrides)
    return ExtractionRun.create(**data)


def test_extraction_run_id_is_deterministic():
    assert make_run().extraction_run_id == make_run().extraction_run_id


def test_extraction_run_changes_when_extractor_version_changes():
    assert make_run().extraction_run_id != make_run(extractor_version="1.1").extraction_run_id


@pytest.mark.parametrize("status", ["SUCCESS", "PARTIAL", "FAILED", "UNSUPPORTED", "REVIEW_REQUIRED"])
def test_supported_extraction_statuses(status):
    assert make_run(status=status).status == status


def test_extraction_run_can_record_missing_source_digest():
    assert make_run(source_sha256=None).source_sha256 is None


def test_extraction_run_rejects_invalid_status_digest_and_counts():
    with pytest.raises(ValueError):
        make_run(status="DONE")
    with pytest.raises(ValueError):
        make_run(output_sha256="not-a-digest")
    with pytest.raises(ValueError):
        make_run(warning_count=-1)
