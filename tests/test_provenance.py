import pytest

from engine.provenance import RuleInputEvidenceBinding


def test_direct_evidence_binding_round_trips():
    binding = RuleInputEvidenceBinding.create(
        rule_id="R-TEST-01",
        context_key="salary_income",
        observation_ids=("EVO-001", "EVO-002"),
        binding_method="direct_evidence",
        verification_status="verified",
    )
    restored = RuleInputEvidenceBinding.from_record(binding.to_record())
    assert restored == binding
    assert restored.observation_ids == ("EVO-001", "EVO-002")


def test_binding_id_is_deterministic_and_content_addressed():
    args = dict(
        rule_id="R-TEST-01", context_key="salary_income",
        observation_ids=("EVO-001",), binding_method="direct_evidence",
        verification_status="unverified",
    )
    assert RuleInputEvidenceBinding.create(**args).binding_id == (
        RuleInputEvidenceBinding.create(**args).binding_id
    )
    first = RuleInputEvidenceBinding.create(**args)
    changed = RuleInputEvidenceBinding.create(**{**args, "observation_ids": ("EVO-002",)})
    assert first.binding_id != changed.binding_id


def test_derived_value_requires_upstream_rule_and_cannot_claim_verified():
    binding = RuleInputEvidenceBinding.create(
        rule_id="R-TEST-02", context_key="taxable_income",
        binding_method="derived_rule_output", verification_status="unverified",
        upstream_rule_ids=("R-TEST-01",),
    )
    assert binding.upstream_rule_ids == ("R-TEST-01",)
    with pytest.raises(ValueError, match="cannot be marked verified"):
        RuleInputEvidenceBinding.create(
            rule_id="R-TEST-02", context_key="taxable_income",
            binding_method="derived_rule_output", verification_status="verified",
            upstream_rule_ids=("R-TEST-01",),
        )


def test_unlinked_input_is_explicit():
    binding = RuleInputEvidenceBinding.create(
        rule_id="R-TEST-01", context_key="unknown_input",
        binding_method="unlinked", verification_status="unlinked",
    )
    assert binding.observation_ids == ()
    assert binding.to_record()["verification_status"] == "unlinked"


@pytest.mark.parametrize("kwargs", [
    dict(binding_method="direct_evidence", verification_status="verified"),
    dict(binding_method="derived_rule_output", verification_status="unverified"),
    dict(binding_method="manual_assertion", verification_status="verified"),
    dict(binding_method="unlinked", verification_status="unverified"),
])
def test_invalid_binding_shapes_are_rejected(kwargs):
    base = dict(rule_id="R-TEST-01", context_key="income")
    with pytest.raises(ValueError):
        RuleInputEvidenceBinding.create(**base, **kwargs)


def test_duplicate_observation_ids_are_rejected():
    with pytest.raises(ValueError, match="duplicates"):
        RuleInputEvidenceBinding.create(
            rule_id="R-TEST-01", context_key="income",
            observation_ids=("EVO-001", "EVO-001"),
            binding_method="direct_evidence", verification_status="verified",
        )


def test_direct_constructor_rejects_tampered_id():
    binding = RuleInputEvidenceBinding.create(
        rule_id="R-TEST-01", context_key="income",
        observation_ids=("EVO-001",),
        binding_method="direct_evidence", verification_status="verified",
    )
    with pytest.raises(ValueError, match="does not match"):
        RuleInputEvidenceBinding(
            binding_id="RIB-tampered", rule_id=binding.rule_id,
            context_key=binding.context_key, observation_ids=binding.observation_ids,
            binding_method=binding.binding_method,
            verification_status=binding.verification_status,
        )
