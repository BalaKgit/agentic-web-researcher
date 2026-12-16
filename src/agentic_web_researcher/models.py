"""Pydantic v2 intelligence schemas with citations."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ClaimVerificationStatus(StrEnum):
    VERIFIED = "verified"
    SINGLE_SOURCE = "single_source"
    UNVERIFIED = "unverified"


class CitedClaim(BaseModel):
    """A factual claim tied to a source URL and verbatim quote span."""

    claim_id: str
    statement: str
    source_url: str
    quote: str
    verification: ClaimVerificationStatus = ClaimVerificationStatus.UNVERIFIED
    corroborating_urls: list[str] = Field(default_factory=list)
    confidence_note: str | None = None


class PricingTier(BaseModel):
    name: str
    price: str | None = None
    billing_period: str | None = None
    features: list[str] = Field(default_factory=list)
    source_url: str
    quote: str | None = None


class TechStackSignal(BaseModel):
    category: str
    technology: str
    evidence: str
    source_url: str
    quote: str | None = None


class CompanyBrief(BaseModel):
    """Structured company or topic intelligence extracted from crawled sources."""

    target: str
    canonical_name: str | None = None
    tagline: str | None = None
    product_positioning: str | None = None
    target_audience: list[str] = Field(default_factory=list)
    pricing_tiers: list[PricingTier] = Field(default_factory=list)
    tech_stack: list[TechStackSignal] = Field(default_factory=list)
    claims: list[CitedClaim] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)


class VerificationSummary(BaseModel):
    verified: int = 0
    single_source: int = 0
    unverified: int = 0

    @property
    def total(self) -> int:
        return self.verified + self.single_source + self.unverified


class IntelligenceReport(BaseModel):
    """Final pipeline output: brief plus verification metadata."""

    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    pipeline_version: str = "1.0.0"
    brief: CompanyBrief
    verification_summary: VerificationSummary
    pages_crawled: int = 0

    def model_dump_json_pretty(self) -> str:
        return self.model_dump_json(indent=2)

    def model_dump_public(self) -> dict[str, Any]:
        return self.model_dump(mode="json")