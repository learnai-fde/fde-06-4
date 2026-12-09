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
            title="Full 60-dispatcher regional rollout",
            owner="J. Morales",
            exit_criteria="Weekly active rate >= 80% and zero open critical feedback items",
        ),
        IterationMilestone(
            milestone_id="M-60",
            horizon_days=60,
            title="Automated tariff sync & first TCO invoice reconciliation",
            owner="K. Patel",
            exit_criteria="Actual monthly TCO within 10% of baseline budget",
        ),
        IterationMilestone(
            milestone_id="M-90",
            horizon_days=90,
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
        engineering_lead_signed_by="VP Engineering",
        operations_lead_signed_by="VP Operations",
        executive_sponsor_signed_by="COO Northwind",
        signed_at=SIGNED_AT,
    )
    data.update(overrides)
    return HandoffSignOffInput(**data)


def test_approves_complete_handoff_with_full_ownership_and_30_60_90_plan() -> None:
    report = evaluate_handoff_readiness(_handoff())
    assert report.handoff_approved is True
    assert report.covered_domain_count == 5
    assert report.required_domain_count == 5
    assert report.covered_horizons == [30, 60, 90]
    assert report.blockers == []


def test_blocks_when_ownership_domain_horizon_or_signoff_is_missing() -> None:
    incomplete = _handoff(
        ownership=_ownership()[:-1],
        iteration_plan=_iterations()[:-1],
        executive_sponsor_signed_by=None,
    )
    report = evaluate_handoff_readiness(incomplete)
    assert report.handoff_approved is False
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
