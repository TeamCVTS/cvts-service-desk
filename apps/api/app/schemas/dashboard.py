from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class VolumeMetric(BaseModel):
    open_total: int
    new_this_week: int
    resolved_this_week: int
    closed_this_week: int
    reopened_this_week: int          # ← NEW
    avg_resolution_hours: float | None
    median_resolution_hours: float | None


class SlaMetric(BaseModel):
    total_with_sla: int
    response_met: int
    response_breached: int
    response_running: int
    resolution_met: int
    resolution_breached: int
    resolution_running: int


class AgeBand(BaseModel):
    label: str
    count: int


class GroupWorkload(BaseModel):
    group_id: UUID
    group_name: str
    open_count: int
    unassigned_count: int


class RecentTicket(BaseModel):
    ticket_id: UUID
    reference: int
    title: str
    status: str
    priority: str
    created_at: datetime


class KnowledgeMetric(BaseModel):
    published_articles: int
    draft_articles: int
    in_review_articles: int
    retired_articles: int
    total_feedback_helpful: int
    total_feedback_not_helpful: int


class FilterOptions(BaseModel):
    customers: list[dict]  # [{id, name}]
    groups: list[dict]     # [{id, name}]
    services: list[dict]   # [{id, name}]


class DashboardFilters(BaseModel):
    period_days: int | None = None      # 7, 30, 90, or None for all-time
    customer_id: UUID | None = None
    group_id: UUID | None = None
    service_id: UUID | None = None


class DashboardSummary(BaseModel):
    volume: VolumeMetric
    sla: SlaMetric
    age_bands: list[AgeBand]
    group_workload: list[GroupWorkload]
    needs_attention: list[RecentTicket]
    knowledge: KnowledgeMetric
    filter_options: FilterOptions
    applied_filters: DashboardFilters
    computed_at: datetime