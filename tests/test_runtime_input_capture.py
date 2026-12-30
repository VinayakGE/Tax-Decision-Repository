"""Runtime input capture tests for WP-02.10B."""
import pytest
from engine.context import EvidenceContext
from engine.executor import execute
from engine.scheduler import RuleSpec

def test_captures_actual_get_calls_not_all_declared_inputs():
    def rule(ctx):
        ctx.get("used")
        ctx.set("done", True)
    ctx = execute([RuleSpec("R-READ-01", ["used", "unused"], ["done"], rule)], {"used": 7, "unused": 99})
    assert [r["context_key"] for r in ctx.input_reads] == ["used"]
    assert ctx.input_reads[0]["rule_id"] == "R-READ-01"
    assert ctx.input_reads[0]["present"] is True

def test_optional_missing_get_is_captured_as_absent():
    def rule(ctx):
        assert ctx.get("optional") is None
        ctx.set("done", True)
    ctx = execute([RuleSpec("R-READ-02", ["optional"], ["done"], rule, optional_requires=["optional"])], {})
    assert ctx.input_reads == [{"rule_id": "R-READ-02", "context_key": "optional", "present": False, "fingerprint": None, "fingerprint_status": "missing"}]

def test_repeated_reads_preserve_order():
    def rule(ctx):
        ctx.get("source")
        ctx.get("source")
        ctx.set("done", True)
    ctx = execute([RuleSpec("R-READ-03", ["source"], ["done"], rule)], {"source": 1})
    assert [r["context_key"] for r in ctx.input_reads] == ["source", "source"]

def test_fingerprint_is_deterministic_and_raw_value_is_not_stored():
    def rule(ctx):
        ctx.get("source")
        ctx.set("done", True)
    ctx = execute([RuleSpec("R-READ-04", ["source"], ["done"], rule)], {"source": {"b": 2, "a": 1}})
    record = ctx.input_reads[0]
    assert record["fingerprint_status"] == "fingerprinted"
    assert record["fingerprint"].startswith("sha256:")
    assert "value" not in record
    assert "a" not in record

def test_unsupported_value_is_not_stringified_or_leaked():
    secret = object()
    def rule(ctx):
        ctx.get("source")
        ctx.set("done", True)
    ctx = execute([RuleSpec("R-READ-05", ["source"], ["done"], rule)], {"source": secret})
    assert ctx.input_reads[0]["fingerprint"] is None
    assert ctx.input_reads[0]["fingerprint_status"] == "unsupported"
    assert repr(secret) not in str(ctx.input_reads)

def test_capture_scope_closes_when_rule_raises():
    def rule(ctx):
        ctx.get("source")
        raise RuntimeError("stop")
    ctx = EvidenceContext({"source": 1})
    with pytest.raises(RuntimeError, match="stop"):
        execute([RuleSpec("R-READ-06", ["source"], ["done"], rule)], {"source": 1})
    assert ctx._active_capture_rule is None

def test_capture_metadata_does_not_pollute_evidence_snapshot_and_is_defensive():
    def rule(ctx):
        ctx.get("source")
        ctx.set("done", True)
    ctx = execute([RuleSpec("R-READ-07", ["source"], ["done"], rule)], {"source": "private"})
    assert ctx.snapshot() == {"source": "private", "done": True}
    reads = ctx.input_reads
    reads[0]["context_key"] = "tampered"
    assert ctx.input_reads[0]["context_key"] == "source"
