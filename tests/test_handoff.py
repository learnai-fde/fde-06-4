"""Tests for Northwind Freight executive readout, ownership matrix, and 30-60-90 day handoff."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError
import pytest

from fde_06_4.handoff import evaluate_handoff_readiness
from fde_06_4.schemas import (
    HandoffSignOffInput,
    IterationMilestone,
    OwnershipResponsibility,
    PilotOutcomeSummary,
)

SIGNED_AT = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)


def _outcomes(**overrides) -> PilotOutcomeSummary:
    data = dict(
        program_name="Northwind Shipping Exception Triage Copilot",
        golden_eval_pass_rate=0.91,
        p95_latency_ms=1420.0,
        weekly_active_adoption_rate=0.88,
        horizon_net_benefit_usd=Decimal("233112.00"),
        payback_month=2,
        known_limitations=[
            "Low-confidence OCR scans route to manual human queue",
            "External customer communications require explicit human approval",
        ],
    )
    data.update(overrides)
    return PilotOutcomeSummary(**data)


def _ownership() -> list[OwnershipResponsibility]:
    return [
        OwnershipResponsibility(
            domain="model_and_prompts",
            primary_owner="A. Sharma",
            backup_owner="R. Menon",
            response_sla_hours=4,
        ),
        OwnershipResponsibility(
            domain="retrieval_and_data_pipelines",
            primary_owner="K. Patel",
            backup_owner="S. Nair",
            response_sla_hours=4,
        ),
        OwnershipResponsibility(
            domain="oncall_and_incident_response",
            primary_owner="M. De Vries",
            backup_owner="L. Jansen",
            response_sla_hours=1,
        ),
        OwnershipResponsibility(
            domain="governance_and_audit",
            primary_owner="E. Lindholm",
            backup_owner="T. Becker",
            response_sla_hours=8,
        ),
        OwnershipResponsibility(
            domain="operator_enablement",
            primary_owner="J. Morales",
            backup_owner="C. Brooks",
            response_sla_hours=8,
        ),
    ]


def _iterations() -> list[IterationMilestone]:
    return [
        IterationMilestone(
            milestone_id="M-30",
            horizon_days=30,
            responsibility_domain="operator_enablement",
            title="Full 60-dispatcher regional rollout",
            owner="J. Morales",
            exit_criteria="Weekly active rate >= 80% and zero open critical feedback items",
        ),
        IterationMilestone(
            milestone_id="M-60",
            horizon_days=60,
            responsibility_domain="retrieval_and_data_pipelines",
            title="Automated tariff sync & first TCO invoice reconciliation",
            owner="K. Patel",
            exit_criteria="Actual monthly TCO within 10% of baseline budget",
        ),
        IterationMilestone(
            milestone_id="M-90",
            horizon_days=90,
            responsibility_domain="model_and_prompts",
            title="Canary evaluation of cost-optimized model routing",
            owner="A. Sharma",
            exit_criteria="Pass trajectory regression gate with >= 20% inference savings",
        ),
    ]


def _handoff(**overrides) -> HandoffSignOffInput:
    data = dict(
        outcomes=_outcomes(),
        ownership=_ownership(),
        iteration_plan=_iterations(),
        engineering_lead_signatory_name="Elena Fischer",
        operations_lead_signatory_name="Javier Morales",
        executive_sponsor_signatory_name="Maya Chen",
        signatory_recorded_at=SIGNED_AT,
    )
    data.update(overrides)
    return HandoffSignOffInput(**data)


def test_approves_complete_handoff_with_full_ownership_and_30_60_90_plan() -> None:
    handoff = _handoff()
    assert handoff.engineering_lead_signatory_name == "Elena Fischer"
    assert handoff.operations_lead_signatory_name == "Javier Morales"
    assert handoff.executive_sponsor_signatory_name == "Maya Chen"
    report = evaluate_handoff_readiness(handoff)
    assert report.readiness_complete is True
    assert report.covered_domain_count == 5
    assert report.required_domain_count == 5
    assert report.covered_horizons == [30, 60, 90]
    assert report.blockers == []


def test_blocks_when_ownership_domain_horizon_or_signoff_is_missing() -> None:
    incomplete = _handoff(
        ownership=_ownership()[:-1],
        iteration_plan=_iterations()[:-1],
        executive_sponsor_signatory_name=None,
    )
    report = evaluate_handoff_readiness(incomplete)
    assert report.readiness_complete is False
    assert report.covered_domain_count == 4
    assert any("operator_enablement" in b for b in report.blockers)
    assert any("90-day" in b for b in report.blockers)
    assert any("executive_sponsor" in b for b in report.blockers)


def test_rejects_same_person_as_primary_and_backup_owner() -> None:
    with pytest.raises(ValidationError, match="distinct people"):
        OwnershipResponsibility(
            domain="model_and_prompts",
            primary_owner="Alex",
            backup_owner="alex",
            response_sla_hours=4,
        )


def test_rejects_duplicate_ownership_domains() -> None:
    dup = _ownership()
    dup[1] = dup[0].model_copy()
    with pytest.raises(ValueError, match="Duplicate ownership domains"):
        evaluate_handoff_readiness(_handoff(ownership=dup))


def test_rejects_payback_beyond_twelve_month_benefit_horizon() -> None:
    with pytest.raises(ValidationError, match="less than or equal to 12"):
        _outcomes(payback_month=13)


def test_blocks_zero_or_negative_net_benefit() -> None:
    for amount in (Decimal("0"), Decimal("-0.01")):
        report = evaluate_handoff_readiness(
            _handoff(outcomes=_outcomes(horizon_net_benefit_usd=amount))
        )
        assert report.readiness_complete is False
        assert any("positive net benefit" in blocker for blocker in report.blockers)


def test_rejects_invalid_quality_rate_and_latency() -> None:
    with pytest.raises(ValidationError, match="between 0.0 and 1.0"):
        _outcomes(golden_eval_pass_rate=1.01)
    with pytest.raises(ValidationError, match="greater than 0"):
        _outcomes(p95_latency_ms=0)


def test_blocks_when_payback_is_missing_even_with_positive_net_benefit() -> None:
    report = evaluate_handoff_readiness(_handoff(outcomes=_outcomes(payback_month=None)))
    assert report.readiness_complete is False
    assert any("payback within 12 months" in blocker for blocker in report.blockers)


def test_report_requires_the_five_defined_operational_domains() -> None:
    from fde_06_4.schemas import ExecutiveHandoffReport

    with pytest.raises(ValidationError, match="required_domain_count must be exactly 5"):
        ExecutiveHandoffReport(
            program_name="Northwind",
            readiness_complete=True,
            covered_domain_count=4,
            required_domain_count=4,
            covered_horizons=[30, 60, 90],
            blockers=[],
        )


def test_rejects_primary_backup_names_equal_after_whitespace_normalization() -> None:
    with pytest.raises(ValidationError, match="distinct people"):
        OwnershipResponsibility(
            domain="model_and_prompts",
            primary_owner="Alex   Morgan",
            backup_owner=" alex Morgan ",
            response_sla_hours=4,
        )


def test_rejects_inconsistent_complete_readiness_report() -> None:
    from fde_06_4.schemas import ExecutiveHandoffReport

    with pytest.raises(ValidationError, match="complete domain and horizon coverage"):
        ExecutiveHandoffReport(
            program_name="Northwind",
            readiness_complete=True,
            covered_domain_count=4,
            required_domain_count=5,
            covered_horizons=[30, 60, 90],
            blockers=[],
        )


def test_rejects_duplicate_or_unsupported_report_horizons() -> None:
    from fde_06_4.schemas import ExecutiveHandoffReport

    base = dict(
        program_name="Northwind",
        readiness_complete=False,
        covered_domain_count=0,
        required_domain_count=5,
        blockers=["Incomplete handoff"],
    )
    with pytest.raises(ValidationError, match="must not contain duplicates"):
        ExecutiveHandoffReport(**base, covered_horizons=[30, 30])
    with pytest.raises(ValidationError, match="only 30, 60, and 90"):
        ExecutiveHandoffReport(**base, covered_horizons=[45])


def test_rejects_blank_report_blocker() -> None:
    from fde_06_4.schemas import ExecutiveHandoffReport

    with pytest.raises(ValidationError, match="blockers must not be blank"):
        ExecutiveHandoffReport(
            program_name="Northwind",
            readiness_complete=False,
            covered_domain_count=0,
            required_domain_count=5,
            covered_horizons=[],
            blockers=["   "],
        )


def test_blocks_milestone_owner_assigned_to_the_wrong_operational_domain() -> None:
    milestones = _iterations()
    milestones[0] = milestones[0].model_copy(
        update={"responsibility_domain": "model_and_prompts"}
    )
    report = evaluate_handoff_readiness(_handoff(iteration_plan=milestones))
    assert report.readiness_complete is False
    assert any(
        "J. Morales (model_and_prompts)" in blocker for blocker in report.blockers
    )


def test_owner_matching_normalizes_case_and_repeated_whitespace() -> None:
    ownership = _ownership()
    ownership[4] = ownership[4].model_copy(
        update={"primary_owner": "  J.   MORALES  "}
    )
    milestones = _iterations()
    milestones[0] = milestones[0].model_copy(
        update={"owner": "j. Morales"}
    )
    report = evaluate_handoff_readiness(
        _handoff(ownership=ownership, iteration_plan=milestones)
    )
    assert not any(
        "j. Morales" in blocker for blocker in report.blockers
    )


def test_rejects_whitespace_only_signatory_name() -> None:
    with pytest.raises(ValidationError, match="engineering_lead_signatory_name must not be blank"):
        _handoff(engineering_lead_signatory_name="   ")


def test_rejects_duplicate_milestone_ids_case_insensitively() -> None:
    duplicate = _iterations()
    duplicate[1] = duplicate[1].model_copy(update={"milestone_id": "m-30"})
    with pytest.raises(ValueError, match="Duplicate milestone_id"):
        evaluate_handoff_readiness(_handoff(iteration_plan=duplicate))


def test_allows_same_signatory_name_across_multiple_roles() -> None:
    handoff = _handoff(
        operations_lead_signatory_name="elena fischer",
    )
    report = evaluate_handoff_readiness(handoff)
    assert report.readiness_complete is True


def test_rejects_naive_signoff_timestamp() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        _handoff(signatory_recorded_at=datetime(2026, 12, 9, 10, 0))


def test_rejects_non_finite_quality_adoption_and_latency_metrics() -> None:
    for field, value in (
        ("golden_eval_pass_rate", float("nan")),
        ("weekly_active_adoption_rate", float("inf")),
        ("p95_latency_ms", float("inf")),
    ):
        with pytest.raises(ValidationError):
            _outcomes(**{field: value})


def test_rejects_duplicate_milestone_ids_after_whitespace_normalization() -> None:
    duplicate = _iterations()
    duplicate[1] = IterationMilestone(**{**duplicate[1].model_dump(), "milestone_id": "  m-30  "})
    with pytest.raises(ValueError, match="Duplicate milestone_id"):
        evaluate_handoff_readiness(_handoff(iteration_plan=duplicate))


def test_rejects_duplicate_milestone_ids_after_internal_whitespace_normalization() -> None:
    milestones = _iterations()
    milestones[0] = IterationMilestone(
        **{**milestones[0].model_dump(), "milestone_id": "M   30"}
    )
    milestones[1] = IterationMilestone(
        **{**milestones[1].model_dump(), "milestone_id": "m 30"}
    )
    with pytest.raises(ValueError, match="Duplicate milestone_id"):
        evaluate_handoff_readiness(_handoff(iteration_plan=milestones))


def test_rejects_boolean_values_for_numeric_metrics() -> None:
    for field in (
        "golden_eval_pass_rate",
        "weekly_active_adoption_rate",
        "p95_latency_ms",
    ):
        with pytest.raises(ValidationError):
            _outcomes(**{field: True})


def test_rejects_non_finite_decimal_net_benefit() -> None:
    for amount in (Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")):
        with pytest.raises(ValidationError):
            _outcomes(horizon_net_benefit_usd=amount)


def test_rejects_blank_known_limitation_entries() -> None:
    with pytest.raises(ValidationError, match="known_limitations must not be blank"):
        _outcomes(known_limitations=["OCR exception", "   "])
