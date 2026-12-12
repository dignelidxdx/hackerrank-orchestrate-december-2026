from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class CampaignRequest:
    case_id: str
    campaign_id: str
    question: str
    as_of: str
    decision_deadline: str
    budget_usd: Decimal
    objective: str
    success_event: str
    outcome_value_usd: Decimal | None
    incentive_cost_usd: Decimal
    secondary_metric: str
    secondary_operator: str
    secondary_limit_pct: Decimal
    source: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_row(cls, row: dict[str, str]) -> "CampaignRequest":
        required = ("case_id", "campaign_id", "as_of", "budget_usd", "objective", "success_event", "secondary_metric", "secondary_operator", "secondary_limit_pct")
        missing = [name for name in required if not row.get(name)]
        if missing:
            raise ValueError(f"Request missing required fields {missing}: {row.get('case_id')}")
        budget = Decimal(row["budget_usd"])
        if budget < 0:
            raise ValueError(f"Negative request budget for {row['case_id']}")
        value = Decimal(row["outcome_value_usd"]) if row.get("outcome_value_usd") else None
        return cls(row["case_id"], row["campaign_id"], row.get("question", ""), row["as_of"], row.get("decision_deadline", ""), budget,
                   row["objective"], row["success_event"], value, Decimal(row.get("incentive_cost_usd") or "0"), row["secondary_metric"], row["secondary_operator"], Decimal(row["secondary_limit_pct"]), dict(row))


@dataclass(frozen=True)
class CampaignStrategy:
    campaign_id: str
    client: str
    metric_family: str
    primary_metric: str
    qualifying_event: str
    outcome_unit: str
    deduplication_rule: str | None
    attribution_window_hours: int | None
    return_treatment: str
    settlement_required: bool
    source_brief: str
    extraction_status: str = "deterministic_brief_parse"
    field_sources: dict[str, str] = field(default_factory=dict)
    normalizer_provider: str | None = None
    normalizer_model: str | None = None
    prompt_schema_version: str = "strategy-v1"
    brief_summary: str | None = None
    ambiguities: list[str] = field(default_factory=list)
    source_excerpts: list[str] = field(default_factory=list)


@dataclass
class EvidenceBundle:
    scopes: list[dict[str, Any]] = field(default_factory=list)
    ads: list[dict[str, Any]] = field(default_factory=list)
    deliveries: list[dict[str, Any]] = field(default_factory=list)
    outcomes: list[dict[str, Any]] = field(default_factory=list)
    secondary: list[dict[str, Any]] = field(default_factory=list)
    limits: list[dict[str, Any]] = field(default_factory=list)
    tests: list[dict[str, Any]] = field(default_factory=list)
    video: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class MetricResult:
    ad_id: str
    scope_id: str
    spend: Decimal
    outcome_count: int
    primary_value: Decimal | int | None
    primary_status: str
    secondary_value: Decimal | None
    secondary_status: str
    secondary_meets_limit: bool | None
    cap_usd: Decimal
    evidence_ids: list[str]
    delivery_ids: list[str]
    creative: dict[str, Any] | None = None
    allocation_usd: Decimal = Decimal("0")
    rank: int | None = None
    performance_status: str = "unranked"


@dataclass
class CampaignPerformance:
    case_id: str
    campaign_id: str
    strategy_family: str
    as_of: str
    candidates: list[MetricResult]
    status: str
    reason: str


@dataclass
class CampaignPlan:
    case_id: str
    allocations: list[dict[str, Any]]
    unallocated_budget_usd: Decimal
    decision_metrics: list[dict[str, Any]]
    creative_recommendations: list[dict[str, Any]]
    comparisons: list[dict[str, Any]]
    evidence_refs: list[dict[str, str]]
    rationale: str
    performance: CampaignPerformance | None = None
    trace: dict[str, Any] = field(default_factory=dict)

    def to_output_row(self) -> dict[str, Any]:
        return {"case_id": self.case_id, "allocations_json": self.allocations, "unallocated_budget_usd": self.unallocated_budget_usd,
                "decision_metrics_json": self.decision_metrics, "creative_recommendations_json": self.creative_recommendations,
                "comparisons_json": self.comparisons, "evidence_refs_json": self.evidence_refs, "rationale": self.rationale}
