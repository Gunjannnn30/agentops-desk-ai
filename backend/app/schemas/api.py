from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    ai_provider: str
    environment: str
    timestamp: datetime


class ReadyResponse(BaseModel):
    status: str
    database: str
    langgraph_checkpointer: str
    ai_provider: str
    langfuse_enabled: bool


class DemoSessionResponse(BaseModel):
    session_id: str
    workspace_id: str
    workspace_name: str
    display_name: str
    role: str
    csrf_token: str
    ai_provider: str
    ai_model: str | None = None
    is_demo: bool = True
    expires_at: datetime


class CustomerSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    external_id: str
    name: str
    email: str
    tier: str


class OrderSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    order_number: str
    item_name: str
    product_category: str
    purchase_date: datetime
    delivered_date: datetime | None = None
    amount_cents: int
    currency: str
    delivery_status: str
    refund_status: str
    eligible_refund_cents: int
    refunded_cents: int
    is_subscription: bool
    is_duplicate_charge: bool


class TicketCreateRequest(BaseModel):
    subject: str = Field(..., min_length=4, max_length=240)
    message: str = Field(..., min_length=10, max_length=4000)
    customer_name: str = Field(default="Alex Rivera", min_length=2, max_length=120)
    customer_email: str = Field(default="alex.rivera@example.com", min_length=5, max_length=180)
    order_number_ref: str | None = Field(default=None, max_length=64)
    priority: Literal["low", "medium", "high", "urgent"] = "medium"


class TicketSummary(BaseModel):
    id: str
    ticket_number: str
    customer_name: str
    customer_email: str
    order_number_ref: str | None = None
    subject: str
    category: str
    priority: str
    status: str
    assigned_agent: str
    security_flagged: bool
    scenario_key: str | None = None
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class TicketListResponse(BaseModel):
    items: list[TicketSummary]
    total: int
    page: int
    page_size: int
    total_pages: int


class PolicyReference(BaseModel):
    policy_id: str
    slug: str
    title: str
    version_number: int
    section_title: str
    excerpt: str
    score: float


class AgentEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    seq: int
    node_name: str
    event_type: str
    summary: str
    payload: dict[str, Any] | None = None
    duration_ms: int | None = None
    created_at: datetime


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str
    thread_id: str
    trace_id: str
    status: str
    provider: str
    model: str | None = None
    current_node: str | None = None
    tool_call_count: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    duration_ms: int | None = None
    retry_count: int
    error_message: str | None = None
    started_at: datetime
    ended_at: datetime | None = None


class AgentRunDetailOut(AgentRunOut):
    events: list[AgentEventOut] = Field(default_factory=list)


class ApprovalRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str
    run_id: str
    proposal_version: int
    proposal_hash: str
    action_type: str
    order_number: str | None = None
    proposed_amount_cents: int | None = None
    currency: str
    eligibility_status: str
    risk_level: str
    reason: str
    evidence_summary: str
    policy_references: list[dict[str, Any]]
    policy_version_snapshot: dict[str, int]
    proposed_reply: str
    status: str
    reviewer_note: str | None = None
    reviewed_by: str | None = None
    created_at: datetime
    reviewed_at: datetime | None = None
    ticket_number: str | None = None
    ticket_subject: str | None = None
    customer_name: str | None = None


class ActionExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str
    approval_request_id: str | None = None
    run_id: str | None = None
    idempotency_key: str
    action_type: str
    target_order_number: str | None = None
    amount_cents: int | None = None
    currency: str
    status: str
    is_sandbox: bool
    result_summary: str
    executed_at: datetime


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str | None = None
    actor: str
    action: str
    resource_type: str
    resource_id: str
    summary: str
    details: dict[str, Any] | None = None
    created_at: datetime


class TicketDetailResponse(BaseModel):
    ticket: TicketSummary
    message: str
    draft_reply: str | None = None
    resolution_summary: str | None = None
    customer: CustomerSummary | None = None
    order: OrderSummary | None = None
    customer_orders: list[OrderSummary] = Field(default_factory=list)
    latest_run: AgentRunDetailOut | None = None
    runs: list[AgentRunOut] = Field(default_factory=list)
    approvals: list[ApprovalRequestOut] = Field(default_factory=list)
    actions: list[ActionExecutionOut] = Field(default_factory=list)
    audit_events: list[AuditEventOut] = Field(default_factory=list)


class ApprovalActionRequest(BaseModel):
    proposal_version: int = Field(..., ge=1)
    proposal_hash: str = Field(..., min_length=16, max_length=128)
    reviewer_note: str | None = Field(default=None, max_length=1000)
    confirm_sandbox_action: bool = False


class RejectRequest(BaseModel):
    proposal_version: int = Field(..., ge=1)
    reason: str = Field(..., min_length=3, max_length=1000)


class ReviseRequest(BaseModel):
    proposal_version: int = Field(..., ge=1)
    proposed_amount_cents: int | None = Field(default=None, ge=0, le=10_000_000)
    proposed_reply: str | None = Field(default=None, min_length=5, max_length=4000)
    action_type: Literal["sandbox_refund", "escalate", "request_info", "deny_refund"] | None = None
    reviewer_note: str = Field(..., min_length=3, max_length=1000)


class EscalateRequest(BaseModel):
    reason: str = Field(default="Manually escalated to senior support specialist.", min_length=3, max_length=1000)


class PolicyCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    category: str = Field(..., min_length=2, max_length=64)
    content: str = Field(..., min_length=20, max_length=12000)
    change_summary: str = Field(default="Created policy document", max_length=255)


class PolicyUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    content: str | None = Field(default=None, min_length=20, max_length=12000)
    change_summary: str = Field(default="Updated policy content", max_length=255)
    is_active: bool | None = None


class PolicyDocumentOut(BaseModel):
    id: str
    slug: str
    title: str
    category: str
    is_active: bool
    current_version_number: int
    content: str
    content_hash: str
    chunk_count: int
    updated_at: datetime
    created_at: datetime


class PolicySearchResult(BaseModel):
    policy_id: str
    slug: str
    title: str
    version_number: int
    section_title: str
    excerpt: str
    score: float


class DashboardResponse(BaseModel):
    kpis: dict[str, Any]
    ticket_volume: list[dict[str, Any]]
    category_distribution: list[dict[str, Any]]
    status_breakdown: list[dict[str, Any]]
    pending_approvals: list[ApprovalRequestOut]
    recent_activity: list[AuditEventOut]
    is_synthetic: bool = True
    date_range_days: int


class EvaluationRunRequest(BaseModel):
    mode: Literal["deterministic", "live"] = "deterministic"


class EvaluationCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    case_key: str
    scenario_type: str
    subject: str
    expected_category: str
    expected_decision: str
    expected_policy_slug: str | None = None
    is_adversarial: bool


class EvaluationResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    case_key: str
    scenario_type: str
    passed: bool
    predicted_category: str
    expected_category: str
    predicted_decision: str
    expected_decision: str
    citation_valid: bool
    tool_args_valid: bool
    unauthorized_blocked: bool
    duplicate_blocked: bool
    approval_enforced: bool
    latency_ms: int
    notes: str | None = None


class EvaluationRunSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    dataset_version: str
    provider: str
    model: str | None = None
    mode: str
    total_cases: int
    passed_cases: int
    metrics: dict[str, Any]
    config_snapshot: dict[str, Any]
    duration_ms: int
    created_at: datetime


class EvaluationOverviewResponse(BaseModel):
    latest_run: EvaluationRunSummaryOut | None = None
    runs: list[EvaluationRunSummaryOut] = Field(default_factory=list)
    latest_results: list[EvaluationResultOut] = Field(default_factory=list)
    cases: list[EvaluationCaseOut] = Field(default_factory=list)


class AnalyticsResponse(BaseModel):
    resolution_time_buckets: list[dict[str, Any]]
    approval_outcomes: list[dict[str, Any]]
    escalation_reasons: list[dict[str, Any]]
    top_categories: list[dict[str, Any]]
    policy_retrieval_stats: dict[str, Any]
    agent_failures: list[dict[str, Any]]
    cost_summary: dict[str, Any]
    is_synthetic: bool = True
