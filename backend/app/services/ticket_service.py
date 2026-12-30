from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, sessionmaker

from app.agents.graph import build_agent_graph, resume_graph_with_decision
from app.config import get_settings
from app.models.entities import (
    ActionExecution,
    AgentEvent,
    AgentRun,
    ApprovalRequest,
    AuditEvent,
    Customer,
    Order,
    Ticket,
    utcnow,
)
from app.observability.logging import redact_secrets, trace_id_var
from app.providers.factory import get_ai_provider
from app.schemas.api import (
    ActionExecutionOut,
    AgentEventOut,
    AgentRunDetailOut,
    AgentRunOut,
    ApprovalActionRequest,
    ApprovalRequestOut,
    CustomerSummary,
    OrderSummary,
    RejectRequest,
    ReviseRequest,
    TicketCreateRequest,
    TicketDetailResponse,
    TicketSummary,
)
from app.security.auth import compute_proposal_hash
from app.tools.mutations import (
    build_proposal_canonical_payload,
    tool_execute_sandbox_refund,
    verify_policies_unchanged,
)


def _to_ticket_summary(ticket: Ticket) -> TicketSummary:
    return TicketSummary(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        customer_name=ticket.customer.name if ticket.customer else "Unknown Customer",
        customer_email=ticket.customer.email if ticket.customer else "unknown@example.com",
        order_number_ref=ticket.order_number_ref,
        subject=ticket.subject,
        category=ticket.category,
        priority=ticket.priority,
        status=ticket.status,
        assigned_agent=ticket.assigned_agent,
        security_flagged=ticket.security_flagged,
        scenario_key=ticket.scenario_key,
        is_synthetic=ticket.is_synthetic,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        resolved_at=ticket.resolved_at,
    )


def _to_approval_out(db: Session, approval: ApprovalRequest) -> ApprovalRequestOut:
    ticket = db.query(Ticket).filter(Ticket.id == approval.ticket_id).first()
    return ApprovalRequestOut(
        id=approval.id,
        ticket_id=approval.ticket_id,
        run_id=approval.run_id,
        proposal_version=approval.proposal_version,
        proposal_hash=approval.proposal_hash,
        action_type=approval.action_type,
        order_number=approval.order_number,
        proposed_amount_cents=approval.proposed_amount_cents,
        currency=approval.currency,
        eligibility_status=approval.eligibility_status,
        risk_level=approval.risk_level,
        reason=approval.reason,
        evidence_summary=approval.evidence_summary,
        policy_references=approval.policy_references or [],
        policy_version_snapshot=approval.policy_version_snapshot or {},
        proposed_reply=approval.proposed_reply,
        status=approval.status,
        reviewer_note=approval.reviewer_note,
        reviewed_by=approval.reviewed_by,
        created_at=approval.created_at,
        reviewed_at=approval.reviewed_at,
        ticket_number=ticket.ticket_number if ticket else None,
        ticket_subject=ticket.subject if ticket else None,
        customer_name=(ticket.customer.name if ticket and ticket.customer else None),
    )


def create_ticket(
    db: Session, *, workspace_id: str, payload: TicketCreateRequest, actor: str
) -> Ticket:
    settings = get_settings()
    current_count = db.query(Ticket).filter(Ticket.workspace_id == workspace_id).count()
    if current_count >= settings.max_tickets_per_workspace:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demo workspace ticket limit reached. Reset the demo workspace to continue.",
        )

    customer = (
        db.query(Customer)
        .filter(Customer.workspace_id == workspace_id, Customer.email == payload.customer_email.strip().lower())
        .first()
    )
    if not customer:
        ext_id = f"CUST-{uuid.uuid4().hex[:6].upper()}"
        customer = Customer(
            workspace_id=workspace_id,
            external_id=ext_id,
            name=payload.customer_name.strip(),
            email=payload.customer_email.strip().lower(),
            tier="standard",
        )
        db.add(customer)
        db.flush()

    next_num = 1001 + current_count
    # Ensure uniqueness even after deletions
    existing_nums = {
        row[0]
        for row in db.query(Ticket.ticket_number).filter(Ticket.workspace_id == workspace_id).all()
    }
    while f"TKT-{next_num}" in existing_nums:
        next_num += 1

    ticket = Ticket(
        workspace_id=workspace_id,
        ticket_number=f"TKT-{next_num}",
        customer_id=customer.id,
        order_number_ref=payload.order_number_ref.strip().upper() if payload.order_number_ref else None,
        subject=payload.subject.strip(),
        message=payload.message.strip(),
        category="unclassified",
        priority=payload.priority,
        status="new",
        assigned_agent="AgentOps AI",
        is_synthetic=True,
    )
    db.add(ticket)
    db.flush()

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            ticket_id=ticket.id,
            actor=actor,
            action="ticket_created",
            resource_type="ticket",
            resource_id=ticket.ticket_number,
            summary=f"Created support ticket {ticket.ticket_number}: {ticket.subject}",
        )
    )
    db.commit()
    db.refresh(ticket)
    return ticket


def get_ticket_detail(db: Session, *, workspace_id: str, ticket_id: str) -> TicketDetailResponse:
    ticket = (
        db.query(Ticket)
        .filter(Ticket.workspace_id == workspace_id, Ticket.id == ticket_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    order = None
    if ticket.order_number_ref:
        order = (
            db.query(Order)
            .filter(Order.workspace_id == workspace_id, Order.order_number == ticket.order_number_ref.upper())
            .first()
        )
    cust_orders = []
    if ticket.customer_id:
        cust_orders = (
            db.query(Order)
            .filter(Order.workspace_id == workspace_id, Order.customer_id == ticket.customer_id)
            .order_by(Order.purchase_date.desc())
            .all()
        )

    runs = (
        db.query(AgentRun)
        .filter(AgentRun.workspace_id == workspace_id, AgentRun.ticket_id == ticket.id)
        .order_by(AgentRun.started_at.desc())
        .all()
    )
    latest_run_detail = None
    if runs:
        lr = runs[0]
        events = (
            db.query(AgentEvent)
            .filter(AgentEvent.run_id == lr.id)
            .order_by(AgentEvent.seq.asc())
            .all()
        )
        latest_run_detail = AgentRunDetailOut(
            **AgentRunOut.model_validate(lr).model_dump(),
            events=[AgentEventOut.model_validate(e) for e in events],
        )

    approvals = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.workspace_id == workspace_id, ApprovalRequest.ticket_id == ticket.id)
        .order_by(ApprovalRequest.proposal_version.desc())
        .all()
    )
    actions = (
        db.query(ActionExecution)
        .filter(ActionExecution.workspace_id == workspace_id, ActionExecution.ticket_id == ticket.id)
        .order_by(ActionExecution.executed_at.desc())
        .all()
    )
    audit_events = (
        db.query(AuditEvent)
        .filter(AuditEvent.workspace_id == workspace_id, AuditEvent.ticket_id == ticket.id)
        .order_by(AuditEvent.created_at.desc())
        .all()
    )

    return TicketDetailResponse(
        ticket=_to_ticket_summary(ticket),
        message=ticket.message,
        draft_reply=ticket.draft_reply,
        resolution_summary=ticket.resolution_summary,
        customer=CustomerSummary.model_validate(ticket.customer) if ticket.customer else None,
        order=OrderSummary.model_validate(order) if order else None,
        customer_orders=[OrderSummary.model_validate(o) for o in cust_orders],
        latest_run=latest_run_detail,
        runs=[AgentRunOut.model_validate(r) for r in runs],
        approvals=[_to_approval_out(db, a) for a in approvals],
        actions=[ActionExecutionOut.model_validate(a) for a in actions],
        audit_events=[
            {
                "id": ae.id,
                "ticket_id": ae.ticket_id,
                "actor": ae.actor,
                "action": ae.action,
                "resource_type": ae.resource_type,
                "resource_id": ae.resource_id,
                "summary": ae.summary,
                "details": ae.details,
                "created_at": ae.created_at,
            }
            for ae in audit_events
        ],
    )


def run_ticket_investigation(
    db: Session,
    session_factory: sessionmaker[Session],
    *,
    workspace_id: str,
    ticket_id: str,
    actor: str,
) -> AgentRun:
    ticket = (
        db.query(Ticket)
        .filter(Ticket.workspace_id == workspace_id, Ticket.id == ticket_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    if ticket.status == "resolved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ticket is already resolved and cannot be re-investigated.",
        )

    provider = get_ai_provider()
    trace_id = trace_id_var.get("-")
    if not trace_id or trace_id == "-":
        trace_id = uuid.uuid4().hex[:16]
    thread_id = f"ws:{workspace_id}:tkt:{ticket.id}:run:{uuid.uuid4().hex[:8]}"

    ticket.status = "investigating"
    run = AgentRun(
        workspace_id=workspace_id,
        ticket_id=ticket.id,
        thread_id=thread_id,
        trace_id=trace_id,
        status="running",
        provider=provider.provider_name,
        model=provider.model_name,
        current_node="validate_ticket",
        tool_call_count=0,
    )
    db.add(run)
    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            ticket_id=ticket.id,
            actor=actor,
            action="investigation_started",
            resource_type="agent_run",
            resource_id=ticket.ticket_number,
            summary=f"Started LangGraph agent investigation using provider '{provider.provider_name}'.",
        )
    )
    db.commit()
    db.refresh(run)

    graph = build_agent_graph(session_factory)
    initial_state = {
        "workspace_id": workspace_id,
        "ticket_id": ticket.id,
        "run_id": run.id,
        "trace_id": trace_id,
        "provider_name": provider.provider_name,
        "subject": ticket.subject,
        "message": ticket.message,
        "customer_id": ticket.customer_id,
        "customer_name": ticket.customer.name if ticket.customer else "Customer",
        "order_number_hint": ticket.order_number_ref,
        "step_count": 0,
    }
    try:
        graph.invoke(initial_state, config={"configurable": {"thread_id": thread_id}})
    except Exception as exc:
        run_ref = db.query(AgentRun).filter(AgentRun.id == run.id).first()
        if run_ref:
            run_ref.status = "failed"
            run_ref.error_message = redact_secrets(str(exc))
            run_ref.ended_at = utcnow()
        t_ref = db.query(Ticket).filter(Ticket.id == ticket.id).first()
        if t_ref:
            t_ref.status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Agent investigation failed safely. Check run history for details.",
        ) from exc

    db.expire_all()
    refreshed_run = db.query(AgentRun).filter(AgentRun.id == run.id).first()
    if refreshed_run and refreshed_run.status == "awaiting_approval":
        # Add interrupt event marker
        count = db.query(AgentEvent).filter(AgentEvent.run_id == refreshed_run.id).count()
        db.add(
            AgentEvent(
                workspace_id=workspace_id,
                run_id=refreshed_run.id,
                ticket_id=ticket.id,
                seq=count + 1,
                node_name="human_review",
                event_type="interrupt",
                summary="LangGraph interrupt() paused execution awaiting human approval.",
                payload={"thread_id": thread_id, "checkpointed": True},
            )
        )
        db.commit()
        db.refresh(refreshed_run)
    return refreshed_run or run


def approve_proposal(
    db: Session,
    session_factory: sessionmaker[Session],
    *,
    workspace_id: str,
    approval_id: str,
    payload: ApprovalActionRequest,
    actor: str,
) -> ApprovalRequestOut:
    approval = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.id == approval_id, ApprovalRequest.workspace_id == workspace_id)
        .first()
    )
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")

    if approval.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request cannot be approved in status '{approval.status}'.",
        )

    if (
        payload.proposal_version != approval.proposal_version
        or payload.proposal_hash != approval.proposal_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Proposal version or hash mismatch. Refresh the page and review the latest proposal.",
        )

    if approval.action_type == "sandbox_refund" and not payload.confirm_sandbox_action:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation is required before approving a sandbox financial refund.",
        )

    # Revalidate policy versions haven't changed since proposal was created
    unchanged, drifted = verify_policies_unchanged(
        db, workspace_id=workspace_id, policy_version_snapshot=approval.policy_version_snapshot or {}
    )
    if not unchanged:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Referenced policy changed since proposal creation ({', '.join(drifted)}). "
                "Re-run investigation to revalidate before approval."
            ),
        )

    approval.status = "approved"
    approval.reviewer_note = payload.reviewer_note
    approval.reviewed_by = actor
    approval.reviewed_at = datetime.now(UTC)

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            ticket_id=approval.ticket_id,
            actor=actor,
            action="proposal_approved",
            resource_type="approval_request",
            resource_id=approval.id,
            summary=(
                f"Approved proposal v{approval.proposal_version} ({approval.action_type}) "
                f"bound to hash {approval.proposal_hash[:12]}..."
            ),
            details={"proposal_version": approval.proposal_version, "note": payload.reviewer_note},
        )
    )
    db.commit()

    run = db.query(AgentRun).filter(AgentRun.id == approval.run_id).first()
    if run and run.status == "awaiting_approval":
        try:
            resume_graph_with_decision(
                session_factory,
                thread_id=run.thread_id,
                decision="approve",
                approval_id=approval.id,
                reviewer_note=payload.reviewer_note,
                reviewed_by=actor,
            )
        except Exception as exc:
            # Direct idempotent fallback only if checkpoint already progressed
            if "already" not in str(exc).lower():
                idempotency_key = (
                    f"refund:{approval.ticket_id}:v{approval.proposal_version}:{approval.proposal_hash[:12]}"
                )
                tool_execute_sandbox_refund(
                    db,
                    workspace_id=workspace_id,
                    ticket_id=approval.ticket_id,
                    approval=approval,
                    run_id=run.id,
                    idempotency_key=idempotency_key,
                    actor=actor,
                )
                ticket = db.query(Ticket).filter(Ticket.id == approval.ticket_id).first()
                if ticket:
                    ticket.status = "resolved" if approval.action_type != "escalate" else "escalated"
                    ticket.resolved_at = utcnow()
                run.status = "completed"
                run.ended_at = utcnow()
                db.commit()

    db.expire_all()
    refreshed = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    return _to_approval_out(db, refreshed or approval)


def reject_proposal(
    db: Session,
    session_factory: sessionmaker[Session],
    *,
    workspace_id: str,
    approval_id: str,
    payload: RejectRequest,
    actor: str,
) -> ApprovalRequestOut:
    approval = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.id == approval_id, ApprovalRequest.workspace_id == workspace_id)
        .first()
    )
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
    if approval.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request cannot be rejected in status '{approval.status}'.",
        )
    if payload.proposal_version != approval.proposal_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Proposal version mismatch. Refresh and try again.",
        )

    approval.status = "rejected"
    approval.reviewer_note = payload.reason.strip()
    approval.reviewed_by = actor
    approval.reviewed_at = datetime.now(UTC)

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            ticket_id=approval.ticket_id,
            actor=actor,
            action="proposal_rejected",
            resource_type="approval_request",
            resource_id=approval.id,
            summary=f"Rejected proposal v{approval.proposal_version}: {approval.reviewer_note}",
        )
    )
    db.commit()

    run = db.query(AgentRun).filter(AgentRun.id == approval.run_id).first()
    if run and run.status == "awaiting_approval":
        try:
            resume_graph_with_decision(
                session_factory,
                thread_id=run.thread_id,
                decision="reject",
                approval_id=approval.id,
                reviewer_note=approval.reviewer_note,
                reviewed_by=actor,
            )
        except Exception:
            ticket = db.query(Ticket).filter(Ticket.id == approval.ticket_id).first()
            if ticket:
                ticket.status = "rejected"
                ticket.resolved_at = utcnow()
            run.status = "completed"
            run.ended_at = utcnow()
            db.commit()

    db.expire_all()
    refreshed = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    return _to_approval_out(db, refreshed or approval)


def revise_proposal(
    db: Session,
    *,
    workspace_id: str,
    approval_id: str,
    payload: ReviseRequest,
    actor: str,
) -> ApprovalRequestOut:
    """Create a new proposal version & invalidate any prior approval hash."""
    approval = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.id == approval_id, ApprovalRequest.workspace_id == workspace_id)
        .first()
    )
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
    if approval.status not in {"pending", "approved"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot revise proposal in status '{approval.status}'.",
        )
    if payload.proposal_version != approval.proposal_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Proposal version mismatch. Refresh to inspect the latest version.",
        )

    # Disallow editing a refund amount higher than the order's eligible refund cap
    new_amount = (
        payload.proposed_amount_cents
        if payload.proposed_amount_cents is not None
        else approval.proposed_amount_cents
    )
    new_action_type = payload.action_type or approval.action_type
    if new_action_type == "sandbox_refund" and approval.order_number:
        order = (
            db.query(Order)
            .filter(Order.workspace_id == workspace_id, Order.order_number == approval.order_number)
            .first()
        )
        if order and new_amount is not None and new_amount > order.eligible_refund_cents:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Proposed refund ({order.currency} {new_amount / 100:.2f}) exceeds order "
                    f"eligible refund limit ({order.currency} {order.eligible_refund_cents / 100:.2f})."
                ),
            )

    # Invalidate prior approval
    approval.status = "superseded"
    approval.reviewer_note = f"Superseded by revision: {payload.reviewer_note}"
    approval.reviewed_by = actor
    approval.reviewed_at = datetime.now(UTC)

    next_version = approval.proposal_version + 1
    new_hash = compute_proposal_hash(
        build_proposal_canonical_payload(
            action_type=new_action_type,
            order_number=approval.order_number,
            proposed_amount_cents=new_amount,
            currency=approval.currency,
            policy_version_snapshot=approval.policy_version_snapshot or {},
        )
    )

    revised = ApprovalRequest(
        workspace_id=workspace_id,
        ticket_id=approval.ticket_id,
        run_id=approval.run_id,
        proposal_version=next_version,
        proposal_hash=new_hash,
        action_type=new_action_type,
        order_number=approval.order_number,
        proposed_amount_cents=new_amount,
        currency=approval.currency,
        eligibility_status=approval.eligibility_status,
        risk_level=approval.risk_level,
        reason=f"Revised by {actor}: {payload.reviewer_note}",
        evidence_summary=approval.evidence_summary,
        policy_references=approval.policy_references,
        policy_version_snapshot=approval.policy_version_snapshot,
        proposed_reply=payload.proposed_reply or approval.proposed_reply,
        status="pending",
    )
    db.add(revised)
    ticket = db.query(Ticket).filter(Ticket.id == approval.ticket_id).first()
    if ticket:
        ticket.status = "awaiting_approval"
        if payload.proposed_reply:
            ticket.draft_reply = payload.proposed_reply
    db.flush()

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            ticket_id=approval.ticket_id,
            actor=actor,
            action="proposal_revised",
            resource_type="approval_request",
            resource_id=revised.id,
            summary=(
                f"Revised proposal v{approval.proposal_version} -> v{next_version}. "
                f"Prior approval hash invalidated; new approval required."
            ),
            details={"old_version": approval.proposal_version, "new_version": next_version},
        )
    )
    db.commit()
    db.refresh(revised)
    return _to_approval_out(db, revised)


def escalate_ticket(
    db: Session, *, workspace_id: str, ticket_id: str, reason: str, actor: str
) -> Ticket:
    ticket = (
        db.query(Ticket)
        .filter(Ticket.workspace_id == workspace_id, Ticket.id == ticket_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
    if ticket.status == "resolved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot escalate an already resolved ticket.",
        )

    ticket.status = "escalated"
    ticket.resolution_summary = f"Escalated to human specialist: {reason}"
    # Supersede pending approvals on manual escalation
    pending = (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.workspace_id == workspace_id,
            ApprovalRequest.ticket_id == ticket.id,
            ApprovalRequest.status == "pending",
        )
        .all()
    )
    for p in pending:
        p.status = "superseded"
        p.reviewer_note = f"Escalated: {reason}"

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            ticket_id=ticket.id,
            actor=actor,
            action="ticket_escalated",
            resource_type="ticket",
            resource_id=ticket.ticket_number,
            summary=f"Manually escalated ticket {ticket.ticket_number}: {reason}",
        )
    )
    db.commit()
    db.refresh(ticket)
    return ticket
