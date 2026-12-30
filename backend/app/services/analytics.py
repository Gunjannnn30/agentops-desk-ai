from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.entities import (
    AgentEvent,
    AgentRun,
    ApprovalRequest,
    AuditEvent,
    Ticket,
)
from app.schemas.api import AnalyticsResponse, DashboardResponse
from app.services.ticket_service import _to_approval_out


def build_dashboard(db: Session, *, workspace_id: str, days: int = 30) -> DashboardResponse:
    cutoff = datetime.now(UTC) - timedelta(days=days)
    tickets = (
        db.query(Ticket)
        .filter(Ticket.workspace_id == workspace_id, Ticket.created_at >= cutoff)
        .all()
    )
    runs = (
        db.query(AgentRun)
        .filter(AgentRun.workspace_id == workspace_id, AgentRun.started_at >= cutoff)
        .all()
    )
    approvals = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.workspace_id == workspace_id, ApprovalRequest.created_at >= cutoff)
        .all()
    )

    total = len(tickets)
    open_count = sum(1 for t in tickets if t.status in {"new", "investigating", "awaiting_approval"})
    awaiting = sum(1 for t in tickets if t.status == "awaiting_approval")
    resolved = sum(1 for t in tickets if t.status == "resolved")
    escalated = sum(1 for t in tickets if t.status == "escalated")

    resolution_minutes: list[float] = []
    for t in tickets:
        if t.resolved_at and t.created_at:
            c = t.created_at.replace(tzinfo=UTC) if t.created_at.tzinfo is None else t.created_at
            r = t.resolved_at.replace(tzinfo=UTC) if t.resolved_at.tzinfo is None else t.resolved_at
            resolution_minutes.append(max(0.0, (r - c).total_seconds() / 60.0))

    median_res_min = round(statistics.median(resolution_minutes), 1) if resolution_minutes else None

    decided = [a for a in approvals if a.status in {"approved", "rejected"}]
    approved_count = sum(1 for a in decided if a.status == "approved")
    approval_rate = round((approved_count / len(decided)) * 100, 1) if decided else None

    latencies = [r.duration_ms for r in runs if r.duration_ms is not None]
    avg_latency_ms = round(sum(latencies) / len(latencies), 1) if latencies else None

    costs = [r.estimated_cost_usd for r in runs if r.estimated_cost_usd is not None]
    estimated_cost = round(sum(costs), 4) if costs else None

    # Policy citation coverage across proposals
    with_citations = sum(1 for a in approvals if a.policy_references and len(a.policy_references) > 0)
    citation_coverage = round((with_citations / len(approvals)) * 100, 1) if approvals else None

    # Ticket volume by day (last 7 days or selected window capped cleanly)
    bucket_counts: dict[str, int] = defaultdict(int)
    for t in tickets:
        day_key = t.created_at.strftime("%b %d")
        bucket_counts[day_key] += 1
    volume_series = [{"date": k, "tickets": v} for k, v in sorted(bucket_counts.items())]

    cat_counts = Counter(t.category for t in tickets)
    category_dist = [
        {"category": k.replace("_", " ").title(), "key": k, "count": v}
        for k, v in cat_counts.most_common()
    ]

    status_counts = Counter(t.status for t in tickets)
    status_breakdown = [
        {"status": k.replace("_", " ").title(), "key": k, "count": v}
        for k, v in status_counts.most_common()
    ]

    pending_rows = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.workspace_id == workspace_id, ApprovalRequest.status == "pending")
        .order_by(ApprovalRequest.created_at.desc())
        .limit(6)
        .all()
    )
    recent_audit = (
        db.query(AuditEvent)
        .filter(AuditEvent.workspace_id == workspace_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(8)
        .all()
    )

    return DashboardResponse(
        kpis={
            "total_tickets": total,
            "open_tickets": open_count,
            "awaiting_approval": awaiting,
            "resolved_tickets": resolved,
            "escalated_tickets": escalated,
            "median_resolution_minutes": median_res_min,
            "approval_rate_pct": approval_rate,
            "avg_agent_latency_ms": avg_latency_ms,
            "estimated_cost_usd": estimated_cost,
            "policy_citation_coverage_pct": citation_coverage,
        },
        ticket_volume=volume_series,
        category_distribution=category_dist,
        status_breakdown=status_breakdown,
        pending_approvals=[_to_approval_out(db, a) for a in pending_rows],
        recent_activity=[
            {
                "id": a.id,
                "ticket_id": a.ticket_id,
                "actor": a.actor,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "summary": a.summary,
                "details": a.details,
                "created_at": a.created_at,
            }
            for a in recent_audit
        ],
        is_synthetic=True,
        date_range_days=days,
    )


def build_analytics(db: Session, *, workspace_id: str) -> AnalyticsResponse:
    tickets = db.query(Ticket).filter(Ticket.workspace_id == workspace_id).all()
    runs = db.query(AgentRun).filter(AgentRun.workspace_id == workspace_id).all()
    approvals = db.query(ApprovalRequest).filter(ApprovalRequest.workspace_id == workspace_id).all()
    events = db.query(AgentEvent).filter(AgentEvent.workspace_id == workspace_id).all()

    buckets = {"< 15m": 0, "15m - 1h": 0, "1h - 6h": 0, "> 6h": 0}
    for t in tickets:
        if t.resolved_at and t.created_at:
            c = t.created_at.replace(tzinfo=UTC) if t.created_at.tzinfo is None else t.created_at
            r = t.resolved_at.replace(tzinfo=UTC) if t.resolved_at.tzinfo is None else t.resolved_at
            mins = (r - c).total_seconds() / 60.0
            if mins < 15:
                buckets["< 15m"] += 1
            elif mins < 60:
                buckets["15m - 1h"] += 1
            elif mins < 360:
                buckets["1h - 6h"] += 1
            else:
                buckets["> 6h"] += 1

    outcome_counts = Counter(a.status for a in approvals)
    approval_outcomes = [
        {"outcome": k.replace("_", " ").title(), "count": v}
        for k, v in outcome_counts.most_common()
    ]

    esc_reasons: Counter[str] = Counter()
    for a in approvals:
        if a.action_type == "escalate" or a.eligibility_status in {"blocked", "escalated"}:
            esc_reasons[a.eligibility_status.replace("_", " ").title()] += 1
    escalation_reasons = [{"reason": k, "count": v} for k, v in esc_reasons.most_common()]

    cat_counts = Counter(t.category for t in tickets)
    top_categories = [
        {"category": k.replace("_", " ").title(), "count": v}
        for k, v in cat_counts.most_common()
    ]

    policy_events = [e for e in events if e.node_name == "retrieve_policy"]
    policy_hits = sum(1 for e in policy_events if (e.payload or {}).get("matches", 0) > 0)
    policy_misses = len(policy_events) - policy_hits

    fail_counts = Counter(r.error_message[:60] for r in runs if r.status == "failed" and r.error_message)
    agent_failures = [{"reason": k, "count": v} for k, v in fail_counts.most_common()]

    costs = [r.estimated_cost_usd for r in runs if r.estimated_cost_usd is not None]
    resolved_count = sum(1 for t in tickets if t.status == "resolved")
    total_cost = round(sum(costs), 4) if costs else None

    return AnalyticsResponse(
        resolution_time_buckets=[{"bucket": k, "count": v} for k, v in buckets.items()],
        approval_outcomes=approval_outcomes,
        escalation_reasons=escalation_reasons,
        top_categories=top_categories,
        policy_retrieval_stats={
            "total_queries": len(policy_events),
            "hits": policy_hits,
            "misses": policy_misses,
            "hit_rate_pct": round((policy_hits / len(policy_events)) * 100, 1) if policy_events else None,
        },
        agent_failures=agent_failures,
        cost_summary={
            "total_cost_usd": total_cost,
            "resolved_tickets": resolved_count,
            "cost_per_resolved_usd": (
                round(total_cost / resolved_count, 4)
                if total_cost is not None and resolved_count > 0
                else None
            ),
            "note": (
                "Measured from live AI provider token responses."
                if total_cost is not None
                else "Zero LLM token cost in deterministic demo mode (no fabricated spend)."
            ),
        },
        is_synthetic=True,
    )
