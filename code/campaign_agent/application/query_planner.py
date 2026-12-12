from __future__ import annotations

from dataclasses import dataclass
from campaign_agent.domain.models import CampaignRequest


@dataclass(frozen=True)
class QuerySpec:
    query_id: str
    sql: str
    parameters: tuple


class QueryPlanner:
    """Builds named, bounded query specs; values are always bind parameters."""

    @staticmethod
    def case_scopes(request: CampaignRequest) -> QuerySpec:
        return QuerySpec(
            query_id="case_scopes.by_case",
            sql="SELECT * FROM case_scopes WHERE case_id=? ORDER BY scope_id",
            parameters=(request.case_id,),
        )
