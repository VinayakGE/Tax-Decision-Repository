"""WP-01B.1 regression tests for explicit rule outcomes and input contracts."""

import pytest

from engine.context import EvidenceContext
from engine.executor import BLOCKED, COMPLETED, FAILED, NOT_APPLICABLE, execute
from engine.rules.income_adjustment import r0031_hra_candidate_2
from engine.rules.wave3a import r0015_taxable_income_assembly, r0022_interest_234abc, r0023_refund_vs_demand
from engine.specs import ALL_SPECS
from engine.scheduler import RuleSpec


def test_r0015_integrity_block_is_not_runtime_failure():
    ctx = execute(
        ALL_SPECS,
        {
            "regime_chosen": "old_regime",
            "classified_income": {},
            "evidence_integrity_checks_passed": False,
            "income_classification_complete": True,
        },
    )
    assert ctx.get("assembly_status") == "blocked_integrity_failure"
    assert ctx.rule_statuses["R-0015"]["status"] == BLOCKED


def test_r0031_non_applicable_hra_is_not_runtime_failure():
    spec = RuleSpec(
        "R-0031",
        ["hra_evidence_status"],
        ["hra_candidate_2", "hra_city_is_metro"],
        r0031_hra_candidate_2,
    )
    ctx = execute(
        [spec],
        {"hra_evidence_status": {"status": "NOT_APPLICABLE"}},
    )
    assert ctx.get("hra_candidate_2") == 0
    assert ctx.rule_statuses["R-0031"]["status"] == NOT_APPLICABLE


def test_r0022_missing_filing_date_uses_documented_default():
    spec = next(spec for spec in ALL_SPECS if spec.rule_id == "R-0022")
    assert "return_filed_date" in spec.optional_requires
    ctx = execute([spec], {"total_tax_new_regime": 10000})
    assert ctx.has("total_interest")
    assert ctx.rule_statuses["R-0022"]["status"] == COMPLETED


def test_r0023_absent_tds_credits_uses_empty_list_default():
    spec = next(spec for spec in ALL_SPECS if spec.rule_id == "R-0023")
    assert "tds_credits_from_26AS" in spec.optional_requires
    ctx = execute(
        [spec],
        {"total_tax_new_regime": 10000, "total_interest": 0},
    )
    assert ctx.get("outcome") == "demand"
    assert ctx.rule_statuses["R-0023"]["status"] == COMPLETED
