from __future__ import annotations

from typing import Protocol

from campaign_agent.domain.models import (
    CampaignRequest,
    CampaignStrategy,
    EvidenceBundle,
)


class RequestRepository(Protocol):
    def load(self) -> list[CampaignRequest]: ...


class BriefRepository(Protocol):
    def get_strategy(self, request: CampaignRequest) -> CampaignStrategy: ...


class CampaignDataRepository(Protocol):
    def get_evidence(self, request: CampaignRequest) -> EvidenceBundle: ...


class TraceRepository(Protocol):
    def write(self, traces: list[dict]) -> None: ...


class OutputRepository(Protocol):
    def write(self, plans: list[dict]) -> None: ...


class BriefNormalizer(Protocol):
    def normalize(self, campaign_id: str, brief: str) -> dict: ...
