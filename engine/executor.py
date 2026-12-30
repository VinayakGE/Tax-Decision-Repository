"""Rule Executor — enforces declared rule inputs and outputs."""

from typing import List

from engine.context import EvidenceContext
from engine.scheduler import RuleSpec, build_schedule


COMPLETED = "COMPLETED"
BLOCKED = "BLOCKED"
NOT_APPLICABLE = "NOT_APPLICABLE"
FAILED = "FAILED"


def execute(specs: List[RuleSpec], initial_evidence: dict) -> EvidenceContext:
    """
    Execute rules in dependency order and enforce each RuleSpec contract.

    Missing mandatory inputs block a rule before invocation. A rule may declare
    optional inputs when its implementation has a safe, documented default.
    Rules may explicitly report BLOCKED or NOT_APPLICABLE after invocation.
    Otherwise every declared output must exist; exceptions and missing outputs
    are failures. A blocked producer naturally blocks dependants whose inputs
    were not produced.
    """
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

            try:
                spec.fn(ctx)
            except Exception as exc:
                ctx.record_rule_status(
                    spec.rule_id, FAILED, error=f"{type(exc).__name__}: {exc}"
                )
                raise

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
