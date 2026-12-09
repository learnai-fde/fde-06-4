"""Deterministic verifier for executive readout completeness, ownership, and iteration plans."""

from __future__ import annotations

from decimal import Decimal
from fde_06_4.schemas import (
    ExecutiveHandoffReport,
    HandoffSignOffInput,
)

REQUIRED_DOMAINS = {
    "model_and_prompts",
    "retrieval_and_data_pipelines",
    "oncall_and_incident_response",
    "governance_and_audit",
    "operator_enablement",
}
REQUIRED_HORIZONS = {30, 60, 90}


def evaluate_handoff_readiness(handoff: HandoffSignOffInput) -> ExecutiveHandoffReport:
    """Check data completeness only; this does not verify approval, authenticate signers, or authorize production use."""
    if not isinstance(handoff, HandoffSignOffInput):
        raise TypeError("handoff must be a HandoffSignOffInput")

    domains = [item.domain for item in handoff.ownership]
    if len(domains) != len(set(domains)):
        raise ValueError("Duplicate ownership domains are not allowed")

    milestone_ids = [item.milestone_id.casefold() for item in handoff.iteration_plan]
    if len(milestone_ids) != len(set(milestone_ids)):
        raise ValueError("Duplicate milestone_id values are not allowed")

    blockers: list[str] = []

    if (
        handoff.outcomes.horizon_net_benefit_usd <= Decimal("0")
        or handoff.outcomes.payback_month is None
    ):
        blockers.append(
            "Pilot outcome summary does not demonstrate positive net benefit and payback within 12 months"
        )

    covered_domains = set(domains)
    missing_domains = sorted(REQUIRED_DOMAINS - covered_domains)
    if missing_domains:
        blockers.append("Missing operational ownership domain(s): " + ", ".join(missing_domains))

    covered_horizons = sorted({item.horizon_days for item in handoff.iteration_plan})
    missing_horizons = sorted(REQUIRED_HORIZONS - set(covered_horizons))
    if missing_horizons:
        blockers.append(
            "Missing iteration plan horizon(s): "
            + ", ".join(f"{day}-day" for day in missing_horizons)
        )

    owners_by_domain = {
        item.domain: {
            " ".join(item.primary_owner.split()).casefold(),
            " ".join(item.backup_owner.split()).casefold(),
        }
        for item in handoff.ownership
    }
    mismatched_milestone_owners = sorted(
        {
            f"{item.owner} ({item.responsibility_domain})"
            for item in handoff.iteration_plan
            if " ".join(item.owner.split()).casefold()
            not in owners_by_domain.get(item.responsibility_domain, set())
        },
        key=str.casefold,
    )
    if mismatched_milestone_owners:
        blockers.append(
            "Milestone owner(s) must be assigned within the matching operational domain: "
            + ", ".join(mismatched_milestone_owners)
        )

    missing_signoffs: list[str] = []
    if not (handoff.engineering_lead_signatory_name or "").strip():
        missing_signoffs.append("engineering_lead")
    if not (handoff.operations_lead_signatory_name or "").strip():
        missing_signoffs.append("operations_lead")
    if not (handoff.executive_sponsor_signatory_name or "").strip():
        missing_signoffs.append("executive_sponsor")
    if handoff.signatory_recorded_at is None:
        missing_signoffs.append("signatory_recorded_at")
    if missing_signoffs:
        blockers.append("Missing required handoff sign-off field(s): " + ", ".join(missing_signoffs))

    return ExecutiveHandoffReport(
        program_name=handoff.outcomes.program_name,
        readiness_complete=not blockers,
        covered_domain_count=len(covered_domains & REQUIRED_DOMAINS),
        required_domain_count=len(REQUIRED_DOMAINS),
        covered_horizons=covered_horizons,
        blockers=blockers,
    )
