"""Runtime dependency and output-contract tests for WP-01B."""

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
        RuleSpec(
            "R-TEST-03",
            ["source"],
            ["partial_result", "required_result"],
            incomplete_producer,
        ),
        RuleSpec(
            "R-TEST-04",
            ["required_result"],
            ["final_result"],
            dependent,
        ),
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
    specs = [
        RuleSpec(
            "R-TEST-05",
            ["source"],
            ["result"],
            lambda ctx: ctx.set("result", "ok"),
        )
    ]
    ctx = execute(specs, {"source": "present"})
    assert ctx.snapshot() == {"source": "present", "result": "ok"}
    assert "rule_statuses" not in ctx.snapshot()


def test_rule_statuses_property_returns_defensive_copy():
    specs = [
        RuleSpec(
            "R-TEST-06",
            ["source"],
            ["result"],
            lambda ctx: ctx.set("result", "ok"),
        )
    ]
    ctx = execute(specs, {"source": "present"})
    statuses = ctx.rule_statuses
    statuses["R-TEST-06"]["status"] = "CORRUPTED"
    statuses["R-TEST-06"]["missing_inputs"].append("injected")
    assert ctx.rule_statuses["R-TEST-06"]["status"] == COMPLETED
    assert ctx.rule_statuses["R-TEST-06"]["missing_inputs"] == []


def test_rule_exception_is_recorded_and_propagated():
    def explode(ctx):
        raise RuntimeError("deliberate test failure")

    specs = [RuleSpec("R-TEST-07", ["source"], ["result"], explode)]

    import pytest

    with pytest.raises(RuntimeError, match="deliberate test failure"):
        execute(specs, {"source": "present"})

    # Exception propagation is deliberate: callers must not continue as if
    # the tax calculation completed. The context is not returned on failure.
