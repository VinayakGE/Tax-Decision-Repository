"""Runtime dependency, output-contract, and input-capture tests."""

import pytest
from engine.executor import BLOCKED, COMPLETED, FAILED, execute
from engine.scheduler import RuleSpec


def test_rule_completes_when_required_inputs_and_outputs_exist():
    def produce(ctx):
        ctx.set("result", ctx.get("source") * 2)

    ctx = execute(
        [RuleSpec("R-TEST-01", ["source"], ["result"], produce)],
        {"source": 21},
    )
    assert ctx.get("result") == 42
    assert ctx.rule_statuses["R-TEST-01"]["status"] == COMPLETED


def test_missing_required_input_blocks_rule_without_running_it():
    called = []

    def should_not_run(ctx):
        called.append(True)
        ctx.set("result", 1)

    ctx = execute(
        [RuleSpec("R-TEST-02", ["missing_source"], ["result"], should_not_run)],
        {},
    )
    assert called == []
    assert not ctx.has("result")
    assert ctx.rule_statuses["R-TEST-02"]["status"] == BLOCKED
    assert ctx.rule_statuses["R-TEST-02"]["missing_inputs"] == ["missing_source"]


def test_missing_declared_output_fails_rule_and_blocks_dependent():
    called = []

    def incomplete_producer(ctx):
        ctx.set("partial_result", 10)

    def dependent(ctx):
        called.append(True)
        ctx.set("final_result", ctx.get("required_result") + 1)

    specs = [
        RuleSpec("R-TEST-03", ["source"], ["partial_result", "required_result"], incomplete_producer),
        RuleSpec("R-TEST-04", ["required_result"], ["final_result"], dependent),
    ]
    ctx = execute(specs, {"source": 10})

    assert ctx.get("partial_result") == 10
    assert not ctx.has("required_result")
    assert not ctx.has("final_result")
    assert called == []
    assert ctx.rule_statuses["R-TEST-03"]["status"] == FAILED
    assert ctx.rule_statuses["R-TEST-03"]["missing_outputs"] == ["required_result"]
    assert ctx.rule_statuses["R-TEST-04"]["status"] == BLOCKED
    assert ctx.rule_statuses["R-TEST-04"]["missing_inputs"] == ["required_result"]


def test_rule_statuses_do_not_pollute_evidence_snapshot():
    specs = [RuleSpec("R-TEST-05", ["source"], ["result"], lambda ctx: ctx.set("result", "ok"))]
    ctx = execute(specs, {"source": "present"})
    assert ctx.snapshot() == {"source": "present", "result": "ok"}
    assert "rule_statuses" not in ctx.snapshot()


def test_rule_statuses_property_returns_defensive_copy():
    specs = [RuleSpec("R-TEST-06", ["source"], ["result"], lambda ctx: ctx.set("result", "ok"))]
    ctx = execute(specs, {"source": "present"})
    statuses = ctx.rule_statuses
    statuses["R-TEST-06"]["status"] = "CORRUPTED"
    statuses["R-TEST-06"]["missing_inputs"].append("injected")
    assert ctx.rule_statuses["R-TEST-06"]["status"] == COMPLETED
    assert ctx.rule_statuses["R-TEST-06"]["missing_inputs"] == []


def test_rule_exception_is_recorded_and_propagated():
    def explode(ctx):
        raise RuntimeError("deliberate test failure")

    with pytest.raises(RuntimeError, match="deliberate test failure"):
        execute([RuleSpec("R-TEST-07", ["source"], ["result"], explode)], {"source": "present"})


def test_runtime_capture_records_has_and_get_access_separately():
    def inspect_inputs(ctx):
        assert ctx.has("present") is True
        assert ctx.has("optional_missing") is False
        assert ctx.get("present") == 7
        ctx.set("result", "ok")

    ctx = execute(
        [RuleSpec("R-TEST-08", ["present"], ["result"], inspect_inputs, optional_requires=["optional_missing"])],
        {"present": 7},
    )
    reads = ctx.input_reads
    assert [(r["context_key"], r["access_method"], r["present"]) for r in reads] == [
        ("present", "has", True),
        ("optional_missing", "has", False),
        ("present", "get", True),
    ]
    assert reads[0]["fingerprint"] is None
    assert reads[0]["fingerprint_status"] == "presence_only"
    assert reads[2]["fingerprint_status"] == "fingerprinted"


def test_has_all_is_captured_as_ordered_presence_reads():
    def inspect(ctx):
        assert ctx.has_all(["first", "second"])
        ctx.set("result", True)

    ctx = execute(
        [RuleSpec("R-TEST-09", ["first", "second"], ["result"], inspect)],
        {"first": 1, "second": 2},
    )
    assert [(r["context_key"], r["access_method"]) for r in ctx.input_reads] == [
        ("first", "has"), ("second", "has")
    ]


def test_capture_is_inactive_after_rule_returns():
    def inspect(ctx):
        ctx.get("source")
        ctx.set("result", True)

    ctx = execute([RuleSpec("R-TEST-10", ["source"], ["result"], inspect)], {"source": 1})
    count = len(ctx.input_reads)
    ctx.has("source")
    ctx.get("source")
    assert len(ctx.input_reads) == count == 1
