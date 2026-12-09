"""Strict Pydantic v2 schemas for executive readout, handoff ownership, and iteration plans."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

OwnershipDomain = Literal[
    "model_and_prompts",
    "retrieval_and_data_pipelines",
    "oncall_and_incident_response",
    "governance_and_audit",
    "operator_enablement",
]
IterationHorizon = Literal[30, 60, 90]


def _non_blank(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be blank")
    return cleaned


def _require_rate(value: float, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a finite float, not bool")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0 or numeric > 1.0:
        raise ValueError(f"{field_name} must be between 0.0 and 1.0")
    return numeric


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class PilotOutcomeSummary(StrictModel):
    """Measured pilot outcomes and explicit limitations presented at executive readout."""

    program_name: str = Field(min_length=1)
    golden_eval_pass_rate: float
    p95_latency_ms: float
    weekly_active_adoption_rate: float
    horizon_net_benefit_usd: Decimal
    payback_month: int | None = Field(default=None, ge=1)
    known_limitations: list[str] = Field(min_length=1)

    @field_validator("program_name")
    @classmethod
    def validate_program_name(cls, value: str) -> str:
        return _non_blank(value, "program_name")

    @field_validator("golden_eval_pass_rate", "weekly_active_adoption_rate")
    @classmethod
    def validate_rates(cls, value: float, info) -> float:
        return _require_rate(value, info.field_name)

    @field_validator("p95_latency_ms")
    @classmethod
    def validate_latency(cls, value: float) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("p95_latency_ms must be a finite number")
        numeric = float(value)
        if not math.isfinite(numeric) or numeric <= 0.0:
            raise ValueError("p95_latency_ms must be greater than 0")
        return numeric

    @field_validator("horizon_net_benefit_usd")
    @classmethod
    def validate_net_benefit(cls, value: Decimal) -> Decimal:
        if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError("horizon_net_benefit_usd must be a finite Decimal")
        return value

    @field_validator("known_limitations")
    @classmethod
    def validate_limitations(cls, values: list[str]) -> list[str]:
        return [_non_blank(item, "known_limitations") for item in values]


class OwnershipResponsibility(StrictModel):
    """Named primary and backup owner with SLA for a post-pilot operational domain."""

    domain: OwnershipDomain
    primary_owner: str = Field(min_length=1)
    backup_owner: str = Field(min_length=1)
    response_sla_hours: int = Field(ge=1)

    @field_validator("primary_owner", "backup_owner")
    @classmethod
    def validate_owners(cls, value: str, info) -> str:
        return _non_blank(value, info.field_name)

    @field_validator("response_sla_hours")
    @classmethod
    def validate_sla(cls, value: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("response_sla_hours must be a positive integer")
        return value

    @model_validator(mode="after")
    def validate_distinct_owners(self) -> "OwnershipResponsibility":
        if self.primary_owner.casefold() == self.backup_owner.casefold():
            raise ValueError("primary_owner and backup_owner must be distinct people")
        return self


class IterationMilestone(StrictModel):
    """30-, 60-, or 90-day post-handoff iteration milestone with owner and exit criteria."""

    milestone_id: str = Field(min_length=1)
    horizon_days: IterationHorizon
    title: str = Field(min_length=1)
    owner: str = Field(min_length=1)
    exit_criteria: str = Field(min_length=1)

    @field_validator("milestone_id", "title", "owner", "exit_criteria")
    @classmethod
    def validate_fields(cls, value: str, info) -> str:
        return _non_blank(value, info.field_name)


class HandoffSignOffInput(StrictModel):
    """Complete executive readout, ownership matrix, iteration plan, and stakeholder sign-offs."""

    outcomes: PilotOutcomeSummary
    ownership: list[OwnershipResponsibility] = Field(min_length=1)
    iteration_plan: list[IterationMilestone] = Field(min_length=1)
    engineering_lead_signed_by: str | None = None
    operations_lead_signed_by: str | None = None
    executive_sponsor_signed_by: str | None = None
    signed_at: datetime | None = None

    @field_validator(
        "engineering_lead_signed_by",
        "operations_lead_signed_by",
        "executive_sponsor_signed_by",
    )
    @classmethod
    def validate_signers(cls, value: str | None, info) -> str | None:
        return None if value is None else _non_blank(value, info.field_name)

    @field_validator("signed_at")
    @classmethod
    def validate_signed_at(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("signed_at must be timezone-aware")
        return value


class ExecutiveHandoffReport(StrictModel):
    """Final handoff readiness decision and itemized blockers."""

    program_name: str = Field(min_length=1)
    handoff_approved: bool
    covered_domain_count: int = Field(ge=0)
    required_domain_count: int = Field(ge=1)
    covered_horizons: list[int] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_consistency(self) -> "ExecutiveHandoffReport":
        if self.handoff_approved and self.blockers:
            raise ValueError("approved handoff report cannot list blockers")
        if not self.handoff_approved and not self.blockers:
            raise ValueError("unapproved handoff report must list at least one blocker")
        return self
