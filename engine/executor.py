"""Rule Executor — enforces declared rule inputs and outputs."""
from typing import List
from engine.context import EvidenceContext
from engine.scheduler import RuleSpec, build_schedule

COMPLETED = "COMPLETED"
BLOCKED = "BLOCKED"
NOT_APPLICABLE = "NOT_APPLICABLE"
FAILED = "FAILED"

def execute(specs: List[RuleSpec], initial_evidence: dict) -> EvidenceContext:
    """Execute rules in dependency order and capture actual context.get reads."""
    ctx = EvidenceContext(initial_evidence)
    waves = build_schedule(specs)
    for wave in waves:
        for spec in wave:
            missing_inputs = [
                key for key in spec.requires
                if key not in spec.optional_requires and not ctx.has(key)
            ]
            if missing_inputs:
                ctx.record_rule_status(spec.rule_id, BLOCKED, missing_inputs=missing_inputs)
                continue
            ctx.begin_input_capture(spec.rule_id)
            try:
                spec.fn(ctx)
            except Exception as exc:
                ctx.record_rule_status(spec.rule_id, FAILED, error=f"{type(exc).__name__}: {exc}")
                raise
            finally:
                ctx.end_input_capture()
            explicit_outcome = ctx.consume_execution_outcome()
            if explicit_outcome in (BLOCKED, NOT_APPLICABLE):
                ctx.record_rule_status(spec.rule_id, explicit_outcome)
                continue
            missing_outputs = [key for key in spec.produces if not ctx.has(key)]
            if missing_outputs:
                ctx.record_rule_status(spec.rule_id, FAILED, missing_outputs=missing_outputs)
                continue
            ctx.record_rule_status(spec.rule_id, COMPLETED)
    return ctx
